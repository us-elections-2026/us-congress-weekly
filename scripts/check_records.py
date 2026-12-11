"""게시 전 기록 확인: 그 호의 링크 점검 결과(links.md)와 Codex 검토 기록(review.md).

    python scripts/check_records.py issues/2026-12-12.qmd
    python scripts/check_records.py --response-only issues/2026-12-12.qmd   # seal 전: 반영 기록만 확인

로컬 publish(codex_review.sh gate)와 GitHub Actions 가 같은 규칙으로 쓴다. 하나라도 어기면 종료 코드 1.

links.md
  - 파일이 있고, "점검 판 sha256" 이 현재 qmd 와 같다(지금 본문을 점검한 결과).
  - 머리줄 집계의 실패가 0 이고, 표의 줄 수와 판정별 수가 집계와 같고, 판정은 "통과"와 "차단, 대조 통과"뿐이다.
  - HTTP 403/429 는 check_links.py 가 API 대조를 거쳐 "차단, 대조 통과"로 적은 것만 허용한다.
review.md
  - 파일이 있고 REVIEW-RESPONSE 표시(반영 기록 미작성)가 없다.
  - Codex 가 실패했으면 "사람 확인 완료" 기록이 있다. 성공했으면 판정 줄이 있고, "지적 N건"이면 반영 기록에
    1 부터 N 까지 번호마다 "반영" 또는 "미반영"이 적혀 있다.
  - 기록된 판 해시가 현재 qmd 의 sha256 과 같다. 기준은 "반영 판 sha256"(codex_review.sh seal 이 적음)이
    있으면 그것, 없으면 "검토 판 sha256"(codex_review.sh run 이 적음).
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

MARK = "<!-- REVIEW-RESPONSE"
HASH_RE = {k: re.compile(rf"^{k} sha256: ([0-9a-f]{{64}})", re.M) for k in ("검토 판", "반영 판", "점검 판")}
FAILED = "Codex 검토 실패 또는 응답 없음"
ROW_RE = re.compile(r"^\| (통과|차단, 대조 통과|실패|[^|]*?) \| .* \| (https?://\S+) \| (.*) \|$")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_links(qmd: Path) -> list[str]:
    f = qmd.with_suffix(".links.md")
    if not f.exists():
        return [f"링크 점검 결과 없음: {f} (check_links.py 실행 필요)"]
    text = f.read_text(encoding="utf-8")
    errs = []
    h = HASH_RE["점검 판"].findall(text)
    if not h:
        errs.append(f"{f}: 점검 판 sha256 기록 없음 (check_links.py 다시 실행)")
    elif h[-1] != sha256(qmd):
        errs.append(f"{f}: 점검 판 sha256 {h[-1][:12]} 이 현재 {qmd.name} 과 다름. 본문이 바뀐 뒤 링크를 다시 점검하지 않았다")
    m = re.search(r"고유 링크 (\d+)개 \(통과 (\d+), 차단, 대조 통과 (\d+), 실패 (\d+)\)", text)
    if not m:
        return errs + [f"{f}: 머리줄의 집계(고유 링크 ... 실패 N)를 찾지 못함"]
    total, ok, blocked, failed = map(int, m.groups())
    if failed:
        errs.append(f"{f}: 깨진 링크 {failed}개")
    rows = [ln for ln in text.splitlines() if ln.startswith("| ") and not ln.startswith("| 판정 |")]
    seen = {"통과": 0, "차단, 대조 통과": 0}
    for ln in rows:
        r = ROW_RE.match(ln)
        if not r or r.group(1) not in seen:
            errs.append(f"{f}: 허용되지 않은 판정 또는 형식: {ln[:120]}")
            continue
        seen[r.group(1)] += 1
        if re.search(r"HTTP (403|429)", r.group(3)) and r.group(1) != "차단, 대조 통과":
            errs.append(f"{f}: 403/429 인데 대조 통과로 적히지 않음: {r.group(2)}")
    if len(rows) != total or seen["통과"] != ok or seen["차단, 대조 통과"] != blocked or total != ok + blocked + failed:
        errs.append(f"{f}: 표({len(rows)}줄, 통과 {seen['통과']}, 차단 대조 {seen['차단, 대조 통과']})와 "
                    f"머리줄 집계({total}개, 통과 {ok}, 차단 대조 {blocked}, 실패 {failed})가 맞지 않음")
    return errs


def check_response(qmd: Path) -> list[str]:
    f = qmd.with_suffix(".review.md")
    if not f.exists():
        return [f"검토 기록 없음: {f} (codex_review.sh run 필요)"]
    text = f.read_text(encoding="utf-8")
    errs = []
    if MARK in text:
        errs.append(f"{f}: 반영 기록 미작성(REVIEW-RESPONSE 표시가 남아 있음)")
    head, _, resp = text.partition("\n## 반영 기록")
    if not resp:
        return errs + [f"{f}: '## 반영 기록' 절이 없음"]
    if FAILED in head:
        if "사람 확인 완료" not in resp:
            errs.append(f"{f}: Codex 가 실패했는데 반영 기록에 '사람 확인 완료, 확인자, 날짜, 확인 범위'가 없음")
        return errs
    v = re.findall(r"^판정: 지적 (없음|([0-9]+)건)", head, re.M)
    if not v:
        return errs + [f"{f}: Codex 판정 줄이 없음"]
    n = int(v[-1][1] or 0)
    missing = [i for i in range(1, n + 1)
               if not re.search(rf"^\s*\**{i}\**\s*[.,)]\s*\**\s*(미반영|반영)", resp, re.M)]
    if missing:
        errs.append(f"{f}: 지적 {n}건 가운데 반영 기록이 없는 번호 {missing} ('번호. 반영 ...' 또는 '번호. 미반영 ...')")
    return errs


def check_review(qmd: Path) -> list[str]:
    errs = check_response(qmd)
    f = qmd.with_suffix(".review.md")
    if not f.exists():
        return errs
    text = f.read_text(encoding="utf-8")
    reviewed = HASH_RE["검토 판"].findall(text)
    sealed = HASH_RE["반영 판"].findall(text)
    want = (sealed or reviewed or [None])[-1]
    kind = "반영 판" if sealed else "검토 판"
    cur = sha256(qmd)
    if want is None:
        errs.append(f"{f}: 검토한 qmd 판의 sha256 기록 없음 (codex_review.sh run 또는 seal 필요)")
    elif want != cur:
        errs.append(f"{f}: {kind} sha256 {want[:12]} 이 현재 {qmd.name} sha256 {cur[:12]} 과 다름. "
                    "검토 뒤 본문이 바뀌었다(다시 검토하거나 반영 기록을 적고 codex_review.sh seal)")
    return errs


def main() -> int:
    args = sys.argv[1:]
    only = "--response-only" in args
    args = [a for a in args if a != "--response-only"]
    if len(args) != 1:
        print(__doc__)
        return 2
    qmd = Path(args[0])
    if not qmd.exists():
        print(f"없음: {qmd}")
        return 1
    if only:
        errs = check_response(qmd)
        for e in errs:
            print(f"기록 확인 실패: {e}")
        return 1 if errs else 0
    errs = check_links(qmd) + check_review(qmd)
    for e in errs:
        print(f"기록 확인 실패: {e}")
    if not errs:
        print(f"기록 확인 통과: {qmd.name} (링크 실패 0, 검토 반영 완료, 해시 일치 {sha256(qmd)[:12]})")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
