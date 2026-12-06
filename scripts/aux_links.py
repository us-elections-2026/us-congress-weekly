#!/usr/bin/env python3.11
"""봇 차단 도메인 링크 옆에 붙일 공식 보조 링크를 찾아 data/<발행일>/aux_links.json 에 적는다.

  python3.11 scripts/aux_links.py data/2026-12-05 issues/2026-12-05.qmd          # 본문에 링크된 대상만 찾아 aux_links.json 작성
  python3.11 scripts/aux_links.py data/2026-12-05 issues/2026-12-05.qmd --apply  # 본문 링크 옆에 붙이기

congress.gov 와 senate.gov 는 자동 요청과 일부 브라우저를 막는다. 그래서 같은 대상을 가리키는 다른 공식 주소를
원천 자료로만 찾아 붙인다. 원천에 없는 주소는 만들지 않는다.
  법안      Congress.gov API /bill/.../text 의 최신 문안 파일 이름(BILLS-...)으로 GovInfo 패키지를 찾고,
            GovInfo API 로 그 패키지가 있음을 확인한 것만 https://www.govinfo.gov/app/details/<패키지>
  위원회 보고서  Congress.gov API /committee-report/.../text 의 파일 이름(CRPT-...)으로 같은 방식
  상원 표결  Voteview S<회기>_rollcalls.csv 에서 상원 롤콜 번호와 회기가 맞는 행의 Voteview 번호로
            https://voteview.com/rollcall/RS<회기><번호4자리>, 그 주소가 200일 때만
결과 형식 {"<원래 주소>": [{"label": "GovInfo 원문", "url": "...", "basis": "..."}]}
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_links import api_get_json, api_key  # noqa: E402

GOVINFO = "https://api.govinfo.gov"


def load(d: Path, name: str) -> list[dict]:
    p = d / name
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def bill_url(bid: str) -> str | None:
    c, t, n = bid.split(":")[1].split("-")
    slug = {"hr": "house-bill", "s": "senate-bill", "hres": "house-resolution", "sres": "senate-resolution",
            "hjres": "house-joint-resolution", "sjres": "senate-joint-resolution",
            "hconres": "house-concurrent-resolution", "sconres": "senate-concurrent-resolution"}.get(t)
    return f"https://www.congress.gov/bill/{c}th-congress/{slug}/{n}" if slug else None


def govinfo_ok(pkg: str) -> bool:
    r = requests.get(f"{GOVINFO}/packages/{pkg}/summary", headers={"X-Api-Key": api_key()}, timeout=30)
    return r.status_code == 200


def latest_package(text_versions: list[dict], prefix: str) -> str | None:
    """text 응답의 formats URL 에서 패키지 이름(BILLS-119hr3495rh 등)을 뽑는다. 최신 날짜 우선."""
    tv = sorted(text_versions, key=lambda v: v.get("date") or "", reverse=True)
    for v in tv:
        for f in v.get("formats") or []:
            m = re.search(rf"({prefix}-[0-9A-Za-z]+)\.(?:htm|pdf|xml)", f.get("url", ""))
            if m:
                return m.group(1)
    return None


SHORT = {"GovInfo 원문": "원문", "Voteview": "Voteview"}


def apply(d: Path, qmd: Path) -> int:
    """본문의 [글자](원래 주소) 뒤에 ([원문](보조 주소))를 붙인다. 이미 붙어 있으면 건너뛴다."""
    aux = json.loads((d / "aux_links.json").read_text(encoding="utf-8"))
    body = qmd.read_text(encoding="utf-8")
    n = 0

    def rep(m):
        nonlocal n
        extra = aux.get(m.group(2))
        if not extra:
            return m.group(0)
        n += 1
        return m.group(0) + " (" + ", ".join(f"[{SHORT.get(x['label'], x['label'])}]({x['url']})" for x in extra) + ")"

    body = re.sub(r"\[([^\]]*)\]\((https?://[^)\s]+)\)(?! \(\[)", rep, body)
    qmd.write_text(body, encoding="utf-8")
    print(f"보조 링크 {n}곳 붙임 -> {qmd}")
    return 0


def main() -> int:
    d, qmd = Path(sys.argv[1]), Path(sys.argv[2])
    if "--apply" in sys.argv[3:]:
        return apply(d, qmd)
    linked = set(re.findall(r"\]\((https?://[^)\s]+)\)", qmd.read_text(encoding="utf-8")))
    out: dict[str, list[dict]] = {}

    # 1. 본문에 링크된 법안
    slug_t = {"house-bill": "hr", "senate-bill": "s", "house-resolution": "hres", "senate-resolution": "sres",
              "house-joint-resolution": "hjres", "senate-joint-resolution": "sjres",
              "house-concurrent-resolution": "hconres", "senate-concurrent-resolution": "sconres"}
    bills = sorted(u for u in linked if re.match(r"https://www\.congress\.gov/bill/\d+th-congress/[a-z-]+/\d+$", u))
    for k, url in enumerate(bills, 1):
        c, slug, n = re.match(r".*/bill/(\d+)th-congress/([a-z-]+)/(\d+)$", url).groups()
        t = slug_t.get(slug)
        if not t:
            continue
        j = api_get_json(f"/bill/{c}/{t}/{n}/text")
        pkg = latest_package((j or {}).get("textVersions") or [], "BILLS")
        if pkg and govinfo_ok(pkg):
            out[url] = [{"label": "GovInfo 원문", "url": f"https://www.govinfo.gov/app/details/{pkg}",
                         "basis": f"Congress.gov API bill/{c}/{t}/{n}/text 최신 문안 {pkg}, GovInfo API 확인"}]
        print(f"[{k}/{len(bills)}] {t}{n} {pkg or '문안 없음'}", flush=True)

    # 2. 본문에 링크된 위원회 보고서
    for r in load(d, "committee_reports.jsonl"):
        if r["source_url"] not in linked:
            continue
        dd = r["data"]
        t = dd["type"].lower()
        j = api_get_json(f"/committee-report/119/{t}/{dd['number']}/text")
        pkg = latest_package((j or {}).get("text") or [], "CRPT")
        if pkg and govinfo_ok(pkg):
            out[r["source_url"]] = [{"label": "GovInfo 원문", "url": f"https://www.govinfo.gov/app/details/{pkg}",
                                     "basis": f"Congress.gov API committee-report/119/{t}/{dd['number']}/text {pkg}, GovInfo API 확인"}]
        print(f"보고서 {dd['citation']} {pkg or '문안 없음'}", flush=True)

    # 3. 본문에 링크된 상원 표결
    sen = [v for v in load(d, "votes.jsonl") if v["chamber"] == "Senate" and v["source_url"] in linked]
    if sen:
        c = sen[0]["data"]["congress"]
        r = requests.get(f"https://voteview.com/static/data/out/rollcalls/S{c}_rollcalls.csv", timeout=120)
        r.raise_for_status()
        vv = {(row["session"], row["clerk_rollnumber"]): row for row in csv.DictReader(io.StringIO(r.text))}
        for v in sen:
            row = vv.get((str(v["data"]["session"]), str(v["data"]["roll"])))
            if not row:
                continue
            u = f"https://voteview.com/rollcall/RS{c}{int(row['rollnumber']):04d}"
            if requests.get(u, timeout=60).status_code == 200:
                out[v["source_url"]] = [{"label": "Voteview", "url": u,
                                         "basis": f"Voteview S{c}_rollcalls.csv 회기 {row['session']} 상원 롤콜 {row['clerk_rollnumber']} = Voteview {row['rollnumber']}, 주소 200 확인"}]

    p = d / "aux_links.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n_g = sum(1 for v in out.values() if v[0]["label"] == "GovInfo 원문")
    print(f"보조 링크: GovInfo {n_g}, Voteview {len(out) - n_g} -> {p} (본문 법안 링크 {len(bills)}, 상원 표결 {len(sen)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
