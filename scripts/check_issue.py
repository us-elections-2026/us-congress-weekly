#!/usr/bin/env python3.11
"""주간호 검증 게이트. 렌더와 게시 전에 반드시 통과해야 한다.

  python3.11 scripts/check_issue.py issues/2026-12-05.qmd            # 초안 점검(EDIT 남아도 경고만)
  python3.11 scripts/check_issue.py issues/2026-12-05.qmd --publish  # 게시 점검(모두 오류)

점검 항목
  1. 일곱 절(①~⑦)이 모두 있는가
  2. 머리말에 week_since, week_until, data_snapshot, review_status 가 있고 스냅샷 폴더가 있는가
  3. 링크: 본문의 모든 http(s) 링크가 스냅샷 자료 안에 있는 주소이거나 원천 주소 목록에서 만들어진 것인가
  4. 숫자: ① 요약과 해설 문단의 숫자가 같은 호의 표나 스냅샷 자료에 나오는가 (원천 밖 수치 차단)
  5. 게시 모드: EDIT 표시가 없고 review_status 가 approved 인가
     (처음 4호는 교수님 검토 후 approved. 그 뒤로는 자동 게시가 approved 로 바꾼다. PROCEDURE.md 참조)
  6. 한국어 글쓰기 규칙: 해설 문단에 중간점(·)과 대시(—, –)가 없는가
종료 코드 1 이면 실패.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = ["## ① 이번 주 요약", "## ② 본회의", "## ③ 위원회", "## ④ 한국 관련",
            "## ⑤ 행정부 연결", "## ⑥ 다음 주 일정", "## ⑦ 기준일과 출처"]
# 자료 레코드에 그대로 담기지 않지만 원천 주소 규칙으로 만들어지는 링크의 앞부분
DERIVED_PREFIXES = ["https://www.congress.gov/bill/119th-congress/", "https://www.majorityleader.gov/",
                    "https://docs.house.gov/Committee/Calendar/"]


def main() -> int:
    path = Path(sys.argv[1])
    publish = "--publish" in sys.argv
    raw = path.read_text(encoding="utf-8")
    errs, warns = [], []
    m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
    fm = yaml.safe_load(m.group(1)) if m else {}
    body = raw[m.end():] if m else raw

    for s in SECTIONS:
        if s not in body:
            errs.append(f"절 없음: {s}")
    for k in ("week_since", "week_until", "data_snapshot", "review_status"):
        if k not in fm:
            errs.append(f"머리말에 {k} 없음")
    snap = ROOT / str(fm.get("data_snapshot", "")) if fm.get("data_snapshot") else None
    if not snap or not (snap / "manifest.json").exists():
        errs.append(f"스냅샷 폴더 없음: {snap}")
        corpus = ""
    else:
        corpus = "\n".join(p.read_text(encoding="utf-8") for p in sorted(snap.iterdir()) if p.suffix in (".jsonl", ".json"))

    # 3. 링크
    for url in sorted(set(re.findall(r"\]\((https?://[^)\s]+)\)", body))):
        if url in corpus or any(url.startswith(p) for p in DERIVED_PREFIXES):
            continue
        errs.append(f"자료에 없는 링크: {url}")

    # 4. 숫자 (표와 자동 생성 문장이 아닌 해설 문단과 요약만)
    tables = "\n".join(l for l in body.splitlines() if l.startswith("|"))
    nums_ok = set(re.findall(r"\d+", tables)) | set(re.findall(r"\d+", corpus))
    nums_ok |= {str(int(n)) for n in nums_ok if n.isdigit() and len(n) < 6}
    prose = _editable_prose(body)
    for n in sorted(set(re.findall(r"(?<![\w.])\d[\d,]*", prose))):
        k = n.replace(",", "")
        if k not in nums_ok and str(int(k)) not in nums_ok:
            errs.append(f"표나 자료에서 찾을 수 없는 숫자: {n}")

    # 5. 게시 모드
    if "<!-- EDIT -->" in body:
        (errs if publish else warns).append(f"EDIT 표시 {body.count('<!-- EDIT -->')}곳 남음")
    if publish and fm.get("review_status") != "approved":
        errs.append(f"review_status 가 approved 아님 ({fm.get('review_status')})")
    if "{EDIT}" in str(fm.get("description", "")) or "EDIT" in str(fm.get("description", "")):
        (errs if publish else warns).append("description 미작성")

    # 6. 기호
    for sym in ("·", "—", "–"):
        if sym in prose:
            errs.append(f"해설 문단에 금지 기호 {sym!r}")

    for w in warns:
        print("경고:", w)
    for e in errs:
        print("오류:", e)
    print("통과" if not errs else f"실패 ({len(errs)}건)")
    return 1 if errs else 0


def _editable_prose(body: str) -> str:
    """사람이나 에이전트가 쓰는 부분만: 요약 블록 안 글, 각 절 머리의 해설 문단.
    표, 머리글, 자동 생성 고정 문장(아래 목록), 다음 주 일정 목록은 제외."""
    fixed = ("단계는 Congress.gov", "발성 표결(voice vote)", "상원 표결은 senate.gov", "이탈표는 같은", "하원은 docs.house.gov",
             "이번 주 최근 행동이", "검색 엔진 결과", "이 밖에 본문에만", "관보 문서와 의회", "하원 시각은",
             "대상 기간은", "상태가 차단", "원천 표기", "[", "**", "<", ":::", "검토 전 초안")
    out = []
    for l in body.splitlines():
        s = l.strip()
        if not s or s.startswith(("|", "#", ": {")) or s.startswith(fixed):
            continue
        if s.startswith("- [") or s.startswith("- On "):  # 일정 목록
            continue
        out.append(s)
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
