#!/usr/bin/env python3.11
"""주간호 링크 점검. 결과는 issues/<발행일>.links.md 에 남고, 실패가 있으면 종료 코드 1.

  python3.11 scripts/check_links.py issues/2026-12-12.qmd

판정
  통과            HTTP 2xx (3xx 따라감). 없는 대상에도 200을 주는 사이트(clerk.house.gov 표결, docs.house.gov
                  회의)는 페이지 안에 그 대상이 실제로 있는지까지 본다
  차단, 대조 통과  봇 차단 도메인(congress.gov, senate.gov는 403, federalregister.gov는 200 "Request Access"
                  확인 페이지)이 막았지만, 주소 형식이 맞고
                  공식 경로(Congress.gov API, Voteview, Federal Register API)로 그 대상이 실재함을 확인함
  실패            404, DNS 오류, 그 밖의 4xx·5xx, 또는 차단 도메인인데 대조에서 대상이 없거나 형식 불명
또한 링크 글자(예 "H.R. 3495")가 가리키는 법안과 주소의 법안이 다르면 실패로 본다.

API 키는 congress_feed 와 같은 방법으로 읽는다(환경변수 DATA_GOV_API_KEY 우선, 없으면 ndaa_korea/.env).
키는 헤더로만 보내고 로그에 쓰지 않는다.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = Path(os.environ.get("DATA_GOV_ENV",
                               str(Path.home() / "Library/CloudStorage/Dropbox/projects/US_Congress/ndaa_korea/.env")))
BLOCKED = ("www.congress.gov", "congress.gov", "www.senate.gov", "senate.gov")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
API = "https://api.congress.gov/v3"
SLUG_TYPE = {"house-bill": "hr", "senate-bill": "s", "house-resolution": "hres", "senate-resolution": "sres",
             "house-joint-resolution": "hjres", "senate-joint-resolution": "sjres",
             "house-concurrent-resolution": "hconres", "senate-concurrent-resolution": "sconres"}
LABEL_TYPE = {"H.R.": "hr", "S.": "s", "H.Res.": "hres", "S.Res.": "sres", "H.J.Res.": "hjres",
              "S.J.Res.": "sjres", "H.Con.Res.": "hconres", "S.Con.Res.": "sconres"}


def api_key() -> str:
    k = os.environ.get("DATA_GOV_API_KEY")
    if not k and ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith("DATA_GOV_API_KEY="):
                k = line.split("=", 1)[1].strip().strip('"')
    if not k:
        raise SystemExit("DATA_GOV_API_KEY 없음")
    return k


_last = 0.0


def _api(path: str) -> requests.Response | None:
    """Congress.gov API 호출. 1.2초 간격(시간당 한도 안), 연결 오류와 429, 5xx는 5번까지 재시도."""
    global _last
    for i in range(5):
        wait = 1.2 - (time.monotonic() - _last)
        if wait > 0:
            time.sleep(wait)
        _last = time.monotonic()
        try:
            r = requests.get(f"{API}{path}", params={"format": "json"}, headers={"X-Api-Key": api_key()}, timeout=60)
        except requests.RequestException:
            time.sleep(5 * 2 ** i)
            continue
        if r.status_code in (429, 500, 502, 503):
            time.sleep(10 * (i + 1))
            continue
        return r
    return None


def api_get(path: str) -> int:
    r = _api(path)
    return r.status_code if r is not None else 0


def api_get_json(path: str) -> dict | None:
    r = _api(path)
    return r.json() if r is not None and r.status_code == 200 else None


_voteview: dict | None = None


def voteview_senate(congress: str) -> dict:
    """(session, 상원 롤콜 번호) -> Voteview 행."""
    global _voteview
    if _voteview is None:
        r = requests.get(f"https://voteview.com/static/data/out/rollcalls/S{congress}_rollcalls.csv", timeout=120)
        r.raise_for_status()
        _voteview = {(row["session"], str(int(row["clerk_rollnumber"]))): row
                     for row in csv.DictReader(io.StringIO(r.text)) if row["clerk_rollnumber"]}
    return _voteview


def fetch(url: str) -> tuple[int | str, str]:
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=30, allow_redirects=True)
        return r.status_code, r.text
    except requests.RequestException as e:
        return type(e).__name__, ""


def soft_check(url: str, html: str) -> tuple[str, str] | None:
    """200 이지만 내용이 비었거나 차단 페이지인 경우. (판정, 근거) 또는 None(문제 없음)."""
    title = (re.search(r"<title>([^<]*)", html) or [None, ""])[1].strip()
    m = re.match(r"https://clerk\.house\.gov/Votes/(\d{4})(\d+)$", url)
    if m and not re.search(rf"Roll Call {m.group(2)}\b", html):
        return "실패", f"HTTP 200이지만 롤콜 {m.group(2)} 페이지가 아님(없는 표결)"
    if url.startswith("https://docs.house.gov/Committee/Calendar/ByEvent.aspx") and 'class="meeting-date"' not in html:
        return "실패", "HTTP 200이지만 회의 정보가 없는 빈 페이지(없는 EventID)"
    m = re.match(r"https://www\.federalregister\.gov/documents/\d{4}/\d{2}/\d{2}/([0-9-]+)/", url)
    if m and "Request Access" in title:
        r = requests.get(f"https://www.federalregister.gov/api/v1/documents/{m.group(1)}.json",
                         params={"fields[]": "html_url"}, timeout=60)
        ok = r.status_code == 200 and r.json().get("html_url") == url
        return ("차단, 대조 통과" if ok else "실패"), f"HTTP 200 확인 페이지(Request Access); Federal Register API {m.group(1)} -> {r.status_code}, 주소 {'일치' if ok else '불일치'}"
    return None


def verify_blocked(url: str, text: str) -> tuple[bool, str]:
    """차단 도메인 주소를 형식과 공식 경로로 대조."""
    m = re.match(r"https://www\.congress\.gov/bill/(\d+)th-congress/([a-z-]+)/(\d+)$", url)
    if m:
        c, slug, n = m.groups()
        t = SLUG_TYPE.get(slug)
        if not t:
            return False, f"법안 종류 슬러그 불명: {slug}"
        lm = re.match(r"^(?:Senate Amendments? to |House Amendments? to )?([HS]\.(?:\s?(?:J\.|Con\.)?\s?Res\.|R\.)?)\s?(\d+)", text.replace("\\", ""))
        if lm:
            lt = LABEL_TYPE.get(lm.group(1).replace(" ", ""))
            if lt and (lt != t or lm.group(2) != n):
                return False, f"링크 글자({text})와 주소({t} {n}) 불일치"
        st = api_get(f"/bill/{c}/{t}/{n}")
        return st == 200, f"API bill/{c}/{t}/{n} -> {st}"
    m = re.match(r"https://www\.congress\.gov/event/(\d+)th-congress/(house|senate)-event/(\d+)$", url)
    if m:
        c, ch, ev = m.groups()
        st = api_get(f"/committee-meeting/{c}/{ch}/{ev}")
        return st == 200, f"API committee-meeting/{c}/{ch}/{ev} -> {st}"
    m = re.match(r"https://www\.congress\.gov/congressional-report/(\d+)th-congress/(house|senate)-report/(\d+)(?:/(\d+))?$", url)
    if m:
        c, ch, n, _part = m.groups()
        t = "hrpt" if ch == "house" else "srpt"
        st = api_get(f"/committee-report/{c}/{t}/{n}")
        return st == 200, f"API committee-report/{c}/{t}/{n} -> {st}"
    m = re.match(r"https://www\.congress\.gov/congressional-record/volume-(\d+)/issue-(\d+)$", url)
    if m:
        v, i = m.groups()
        st = api_get(f"/daily-congressional-record/{v}/{i}")
        return st == 200, f"API daily-congressional-record/{v}/{i} -> {st}"
    m = re.match(r"https://www\.senate\.gov/legislative/LIS/roll_call_votes/vote(\d{3})(\d)/vote_(\d{3})_(\d)_(\d{5})\.htm$", url)
    if m:
        c1, s1, c2, s2, roll = m.groups()
        if (c1, s1) != (c2, s2):
            return False, "주소 안 회기 표기 불일치"
        row = voteview_senate(c1).get((s1, str(int(roll))))
        if not row:
            return False, f"Voteview에 상원 {c1}-{s1} 롤콜 {int(roll)} 없음"
        return True, f"Voteview 상원 {c1}-{s1} 롤콜 {int(roll)} = {row['date']} {row['bill_number']} {row['vote_question']}"
    return False, "차단 도메인인데 대조 규칙이 없는 주소 형식"


def main() -> int:
    qmd = Path(sys.argv[1])
    qmd_sha = hashlib.sha256(qmd.read_bytes()).hexdigest()
    body = qmd.read_text(encoding="utf-8")
    links = re.findall(r"\[([^\]]*)\]\((https?://[^)\s]+)\)", body)
    seen: dict[str, str] = {}
    for text, url in links:
        seen.setdefault(url, text)
    rows, fails, counts = [], 0, {"통과": 0, "차단, 대조 통과": 0, "실패": 0}
    for url, text in seen.items():
        code, html = fetch(url)
        host = re.match(r"https?://([^/]+)", url).group(1)
        if isinstance(code, int) and 200 <= code < 300:
            verdict, note = "통과", f"HTTP {code}"
            soft = soft_check(url, html)
            if soft:
                verdict, note = soft
            # 차단 도메인이 200을 주었더라도 법안 글자와 주소 대조는 한다
            if host in BLOCKED and "/bill/" in url:
                ok, why = verify_blocked(url, text)
                if not ok:
                    verdict, note = "실패", why
        elif host in BLOCKED and code in (403, 429):
            ok, why = verify_blocked(url, text)
            if why.endswith("-> 0"):
                why += " (API 응답 없음. 대상이 없다는 뜻이 아니므로 다시 돌린다)"
            verdict, note = ("차단, 대조 통과" if ok else "실패"), f"HTTP {code}; {why}"
        else:
            verdict, note = "실패", f"HTTP {code}"
        counts[verdict] += 1
        fails += verdict == "실패"
        rows.append((verdict, text, url, note))
        print(f"{verdict}\t{url}\t{note}", flush=True)

    out = qmd.with_suffix(".links.md")
    order = {"실패": 0, "차단, 대조 통과": 1, "통과": 2}
    rows.sort(key=lambda r: (order[r[0]], r[2]))
    esc = lambda s: s.replace("|", "\\|")
    lines = [f"# 링크 점검 {qmd.name}", "",
             f"실행 {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}. 고유 링크 {len(seen)}개 "
             f"(통과 {counts['통과']}, 차단, 대조 통과 {counts['차단, 대조 통과']}, 실패 {counts['실패']}).", "",
             f"점검 판 sha256: {qmd_sha}", "",
             "차단, 대조 통과는 사이트가 자동 요청을 막아 직접 열어 보지 못했지만 Congress.gov API, Voteview, Federal Register API로 대상이 실재함을 확인한 링크다.", "",
             "| 판정 | 링크 글자 | 주소 | 근거 |", "|---|---|---|---|"]
    lines += [f"| {v} | {esc(t)} | {u} | {esc(n)} |" for v, t, u, n in rows]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"링크 점검: 통과 {counts['통과']}, 차단, 대조 통과 {counts['차단, 대조 통과']}, 실패 {counts['실패']} -> {out}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
