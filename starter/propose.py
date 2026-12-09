import json
import re
import shutil
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    if any(cluster.get("split") != "dev" for cluster in clusters):
        raise ValueError("Chỉ nhận cụm thuộc dev")
    keep = ("suite", "passed", "attempt", "failed_tags")
    cards = []
    for cluster in clusters[:max(0, min(3, max_cards))]:
        events = [{key: item["event"][key] for key in keep if key in item["event"]}
                  for item in cluster.get("evidence", [])]
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})
    config_dir = Path(config_dir)
    paths = ["system_prompt.md"] + sorted(
        path.relative_to(config_dir).as_posix() for path in (config_dir / "skills").glob("*.md")
    ) + ["memory.jsonl"]
    config = {name: (config_dir / name).read_text(encoding="utf-8")
              for name in paths if (config_dir / name).is_file()}
    task = ("You improve a bugfix agent by changing exactly one configuration file "
            "(system prompt, one skill, or memory). Use only the dev failure cards and the "
            "current config. Reply with one JSON object: change_type, target_file, content, "
            "target_cluster, hypothesis, predicted_delta_pp, predicted_token_change_pct.")
    body = json.dumps({"split": "dev", "cards": cards, "config": config},
                      ensure_ascii=False, sort_keys=True)
    return [{"role": "system", "content": task}, {"role": "user", "content": body}]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    target = proposal.target_file
    kinds = {
        "edit_prompt": target == "system_prompt.md",
        "add_memory": target == "memory.jsonl",
        "add_skill": re.fullmatch(r"skills/[\w-]+\.md", target) is not None,
    }
    if not kinds.get(proposal.change_type):
        raise ValueError("change_type hoặc target_file ngoài bề mặt cho phép")
    if out_dir.exists():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    source = base_dir / target
    if proposal.change_type == "add_skill" and source.exists():
        raise ValueError("Skill đã tồn tại")
    before = source.read_text(encoding="utf-8") if source.is_file() else ""
    if proposal.change_type == "edit_prompt":
        after = proposal.content
    elif proposal.change_type == "add_skill":
        after = proposal.content
    else:
        after = before + ("" if not before or before.endswith("\n") else "\n") + proposal.content.strip() + "\n"
    if after == before or not after.strip():
        raise ValueError("Thay đổi rỗng")
    shutil.copytree(base_dir, out_dir, symlinks=True)
    destination = out_dir / target
    destination.parent.mkdir(parents=True, exist_ok=True)
    with open(destination, "w", encoding="utf-8", newline="") as handle:
        handle.write(after)
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
