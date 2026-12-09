# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    ids = sorted(lock["tasks"])
    seen = {}
    for label, version, rows in (("base", "v0", base), ("cand", "v1", cand)):
        if not isinstance(rows, list):
            raise EvidenceError(f"Trace {label} không phải danh sách")
        parsed = []
        for row in rows:
            try:
                parsed.append(TraceRow.from_dict(dict(row)))
            except (TypeError, ValueError, KeyError, AttributeError) as exc:
                raise EvidenceError(f"Dòng trace {label} sai hợp đồng: {exc}") from exc
        got = [row.task_id for row in parsed]
        if len(set(got)) != len(got):
            raise EvidenceError(f"Trace {label} có task_id trùng")
        if set(got) != set(ids):
            raise EvidenceError(f"Trace {label} không khớp tập task_id của lock ({len(set(got))}/{len(ids)})")
        config = lock["base_hash"] if version == "v0" else lock["cand_hash"]
        for row in parsed:
            entry = lock["tasks"][row.task_id]
            checks = (
                (row.split == "val", "split khác val"),
                (row.version == version, "version sai"),
                (row.config_hash == config, "config_hash không khớp lock"),
                (row.task_hash == entry["sha256"], "task_hash không khớp lock"),
                (row.family == entry["family"], "family không khớp lock"),
                (row.protected == entry["protected"], "protected không khớp lock"),
                (row.evaluator_hash == lock["evaluator_hash"], "evaluator_hash không khớp lock"),
                (row.budget_hash == lock["budget_hash"], "budget_hash không khớp lock"),
                (row.lock_hash == lock["lock_hash"], "lock_hash không khớp lock"),
            )
            for ok, message in checks:
                if not ok:
                    raise EvidenceError(f"{label} {row.task_id}: {message}")
            calls = row.usage.get("call_ids")
            if (not isinstance(calls, list) or not 1 <= len(calls) <= 3 or len(set(map(str, calls))) != len(calls)
                    or not all(isinstance(call, str) and call for call in calls)):
                raise EvidenceError(f"{label} {row.task_id}: call_ids phải gồm 1 đến 3 phần tử khác nhau")
        seen[label] = {row.task_id: row for row in parsed}
    identity = {(row.mode, row.model, row.seed, row.run_id)
                for group in seen.values() for row in group.values()}
    if len(identity) != 1:
        raise EvidenceError("Hai nhánh phải cùng mode, model, seed và run_id")
    for index, task_id in enumerate(ids):
        first, second = (("base", "cand") if index % 2 == 0 else ("cand", "base"))
        for label, expected in ((first, 2 * index), (second, 2 * index + 1)):
            if type(seen[label][task_id].pair_order) is not int or seen[label][task_id].pair_order != expected:
                raise EvidenceError(f"{label} {task_id}: pair_order phải là {expected}")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    before = {row["task_id"]: row for row in base}
    after = {row["task_id"]: row for row in cand}
    if set(before) != set(after) or len(before) != len(base) or len(after) != len(cand):
        raise EvidenceError("Hai trace không ghép cặp được theo task_id")
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for task_id in sorted(before):
        old, new = bool(before[task_id]["passed"]), bool(after[task_id]["passed"])
        if old and new:
            table["n11"] += 1
        elif not old and not new:
            table["n00"] += 1
        else:
            direction = "b" if new else "c"
            table[direction] += 1
            is_protected = task_id in protected
            if direction == "c" and is_protected:
                table["c_protected"] += 1
            table["flips"].append({"task_id": task_id, "family": before[task_id]["family"],
                                   "direction": direction, "protected": is_protected})
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    for value in (b, c):
        if type(value) is not int or value < 0:
            raise ValueError("b và c phải là số nguyên không âm")
    total = b + c
    if total == 0:
        return 1.0
    tail = sum(comb(total, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** total)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    eps = 1e-9
    gain = stats["b"] - stats["c"]
    reasons = []
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {gain} thấp hơn ngưỡng {prereg['min_net_gain']}")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số bài bị làm hỏng c = {stats['c']} vượt ngưỡng {prereg['max_broken']}")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Bài protected bị hỏng {stats['c_protected']} vượt ngưỡng {prereg['max_protected_broken']}")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Lỗi critical {stats['critical']} vượt ngưỡng {prereg['max_critical']}")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"] + eps:
        reasons.append(f"Token tăng {stats['token_increase_pct']:.2f}% vượt ngưỡng {prereg['max_token_increase_pct']}%")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"] + eps:
        reasons.append(f"p = {stats['p_value']:.4f} lớn hơn alpha {prereg['alpha']}")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
