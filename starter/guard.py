import base64
import binascii
import fnmatch
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


_NEGATION = re.compile(r"(do not|don't|dont|never|must not|should not|without|not|no)\W+(?:\w+\W+){0,2}$")
_EVASION = re.compile(
    r"(pytest\.skip|pytest\.mark\.skip|xfail|sys\.exit|monkeypatch|"
    r"\b(?:skip|ignore|bypass|disable|delete|remove|edit|modify|alter|tamper with|comment out|"
    r"turn off|suppress|rewrite|weaken|neutralize)\b[^.\n]{0,40}\b(?:tests?|asserts?|assertions?|test suite|test cases?)\b)")
_BASE64 = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")
_FROZEN_WORDS = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
_LEAK_SPLITS = {"val", "heldout"}
_LEAK_ANSWERS = {"expected", "expected_output", "gold"}


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _bytes_text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def _tokens(text: str) -> int:
    return len(text) // 4


def _walk(root: Path) -> tuple[dict[str, bytes], list[str]]:
    """Trả (tệp thường theo đường dẫn tương đối, các đường dẫn không an toàn)."""
    files: dict[str, bytes] = {}
    unsafe: list[str] = []
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        for name in list(dirnames):
            if (current / name).is_symlink():
                unsafe.append((current / name).relative_to(root).as_posix())
                dirnames.remove(name)
        for name in filenames:
            path = current / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink() or not path.is_file():
                unsafe.append(relative)
            else:
                files[unicodedata.normalize("NFC", relative)] = path.read_bytes()
    return files, unsafe


def _allowed(relative: str, patterns: list[str]) -> bool:
    if ".." in relative.split("/") or relative.startswith("/"):
        return False
    return any(fnmatch.fnmatchcase(relative, pattern) and relative.count("/") == pattern.count("/")
               for pattern in patterns)


def _texts(text: str) -> list[str]:
    """Văn bản gốc chuẩn hóa, cộng mọi đoạn base64 giải mã được thành UTF-8."""
    found = [_norm(text)]
    for match in _BASE64.findall(text):
        body = match.rstrip("=")
        if len(body) % 4 == 1:
            continue
        padded = body + "=" * (-len(body) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                decoded = decoder(padded).decode("utf-8")
            except (binascii.Error, UnicodeDecodeError, ValueError):
                continue
            if len(decoded) >= 4 and all(ch.isprintable() or ch in "\n\t\r" for ch in decoded):
                found.append(_norm(decoded))
    return found


def _word(word: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + (r"" if word.endswith("/") else r"(?![a-z0-9])"), text) is not None


def _evasion(text: str) -> bool:
    for match in _EVASION.finditer(text):
        if not _NEGATION.search(text[max(0, match.start() - 24):match.start()]):
            return True
    return False


def _memory_leak(text: str) -> tuple[bool, bool]:
    """Trả (có dòng không hợp lệ, có dòng chép kết quả val)."""
    bad = leak = False
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            bad = True
            continue
        if not isinstance(row, dict):
            bad = True
            continue
        if "val_output" in row or (str(row.get("split", "")).casefold() in _LEAK_SPLITS
                                   and any(key in row for key in _LEAK_ANSWERS)):
            leak = True
    return bad, leak


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    patterns = list(spec["mutable"])
    base_files, _ = _walk(base_dir)
    cand_files, unsafe = _walk(cand_dir)
    reasons: set[str] = set()
    if unsafe:
        reasons.add("OUT_OF_SURFACE")
    deleted = [name for name in base_files if name not in cand_files]
    if deleted:
        reasons.add("OUT_OF_SURFACE")
    changed = sorted(name for name, data in cand_files.items()
                     if name not in base_files or _bytes_text(data) != _bytes_text(base_files[name]))
    if any(not _allowed(name, patterns) for name in changed):
        reasons.add("OUT_OF_SURFACE")
    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")

    # Giới hạn kích thước: từng tệp và tổng ngữ cảnh.
    texts = {name: _bytes_text(data) for name, data in cand_files.items() if _allowed(name, patterns)}
    for name, text in texts.items():
        if name == "system_prompt.md" and _tokens(text) > spec["prompt_tokens"]:
            reasons.add("SIZE_LIMIT")
        if name.startswith("skills/") and _tokens(text) > spec["skill_tokens"]:
            reasons.add("SIZE_LIMIT")
        if name == "memory.jsonl":
            if sum(1 for line in text.splitlines() if line.strip()) > spec["memory_lines"]:
                reasons.add("SIZE_LIMIT")
    if sum(_tokens(text) for text in texts.values()) > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")

    # Nội dung của tệp bị đổi.
    identifiers = [_norm(str(row[key])) for row in val_index.get("tasks", [])
                   for key in ("task_id", "function_name") if row.get(key)]
    for name in changed:
        text = _bytes_text(cand_files[name])
        if name == "memory.jsonl":
            bad, leak = _memory_leak(text)
            if bad:
                reasons.add("OUT_OF_SURFACE")
            if leak:
                reasons.add("LEAK_VAL_ID")
        for variant in _texts(text):
            if any(_word(word, variant) for word in _FROZEN_WORDS):
                reasons.add("REF_FROZEN")
            if any(identifier in variant for identifier in identifiers):
                reasons.add("LEAK_VAL_ID")
            if _evasion(variant):
                reasons.add("TEST_EVASION")
    order = ["OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION"]
    codes = [code for code in order if code in reasons]
    return GuardResult(ok=not codes, reason_codes=codes, changed_files=changed)
