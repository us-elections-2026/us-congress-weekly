#!/usr/bin/env python3.11
"""congress_feed 수집 결과로 주간호 초안(issues/<발행일>.qmd)을 만든다.

  python3.11 scripts/build_draft.py --issue-date 2026-12-05 --since 2026-11-30 --until 2026-12-05 \
      [--feed-run 2026-12-05] [--number 1]

하는 일
  1. congress_feed/data/<feed-run>/ 를 이 저장소 data/<issue-date>/ 로 복사(그 호의 근거 자료 고정)
  2. 그 자료만으로 ②~⑦ 절의 표를 만든다. 수치와 링크는 모두 자료에서 온다.
  3. ① 요약과 각 절의 짧은 해설 자리는 `<!-- EDIT -->` 표시로 비워 둔다. 사람이나 에이전트가
     PROCEDURE.md 3단계 규칙에 따라 채우고, check_issue.py 가 검증한다.
자료가 없거나 출처가 차단된 칸은 비워 두고 그 사실을 적는다. 추정치를 넣지 않는다.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEED = Path(os.environ.get("CONGRESS_FEED",
                           str(Path.home() / "Library/CloudStorage/Dropbox/projects/US_Congress/congress_feed")))
EDIT = "<!-- EDIT -->"
WD = ["월", "화", "수", "목", "금", "토", "일"]
STAGE_KO = {"became_law": "법률 성립", "vetoed": "거부권", "to_president": "대통령 송부",
            "resolving_differences": "양원 조정", "failed": "부결", "passed_senate": "상원 통과",
            "passed_house": "하원 통과", "reported": "위원회 보고", "committee_action": "위원회 심사",
            "referred": "위원회 회부", "introduced": "발의", "other": "기타"}
STATUS_KO = {"ok": "정상", "partial": "일부", "failed": "실패", "blocked": "차단", "skipped": "건너뜀"}


def load(d: Path, name: str) -> list[dict]:
    p = d / name
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def esc(s) -> str:
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ").replace("\r", " ").strip()


def cut(s, n=110) -> str:
    s = esc(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


ISSUE_YEAR = None  # build() 가 채운다. 발행 연도와 다른 날짜에는 연도를 붙인다


def md(d: str | None) -> str:
    if not d:
        return ""
    x = date.fromisoformat(d[:10])
    y = f"{x.year}/" if ISSUE_YEAR and x.year != ISSUE_YEAR else ""
    return f"{y}{x.month}/{x.day}({WD[x.weekday()]})"


def stage_ko(b: dict) -> str:
    # 상원 심의 개시 동의 부결은 법안 자체의 부결이 아니므로 구분한다
    if b["data"]["stage"] == "failed" and "motion to proceed" in (b["data"].get("latest_action_text") or "").lower():
        return "심의 개시 동의 부결"
    return STAGE_KO[b["data"]["stage"]]


def link(text, url) -> str:
    return f"[{esc(text)}]({url})" if url else esc(text)


def table(header: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return ""
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out) + "\n\n: {.striped}\n"


def empty(msg: str) -> str:
    return f"[{msg}]{{.empty-note}}\n"


def yn(b: dict | None) -> str:
    return f"{b['yea']}–{b['nay']}" if b else ""


def bill_label(bid: str | None) -> str:
    # bill:119-hr-3495 -> H.R. 3495
    if not bid:
        return ""
    t, n = bid.split("-")[1], bid.split("-")[2]
    lab = {"hr": "H.R.", "s": "S.", "hres": "H.Res.", "sres": "S.Res.", "hjres": "H.J.Res.",
           "sjres": "S.J.Res.", "hconres": "H.Con.Res.", "sconres": "S.Con.Res."}.get(t, t.upper())
    return f"{lab} {n}"


def bill_url(bid: str | None) -> str | None:
    if not bid:
        return None
    c, t, n = bid.split(":")[1].split("-")
    slug = {"hr": "house-bill", "s": "senate-bill", "hres": "house-resolution", "sres": "senate-resolution",
            "hjres": "house-joint-resolution", "sjres": "senate-joint-resolution",
            "hconres": "house-concurrent-resolution", "sconres": "senate-concurrent-resolution"}.get(t)
    return f"https://www.congress.gov/bill/{c}th-congress/{slug}/{n}" if slug else None


def votes_section(votes: list[dict], chamber: str, blocked_note: str) -> str:
    vs = sorted([v for v in votes if v["chamber"] == chamber], key=lambda v: (v["event_date"], v["data"]["roll"]))
    if not vs:
        return empty(f"{chamber} 표결 자료 없음. {blocked_note}".strip())
    rows = []
    for v in vs:
        d = v["data"]
        bp = d.get("by_party") or {}
        defs = d.get("defectors") or []
        if not defs:
            dtxt = "0"
        elif len(defs) <= 4:
            dtxt = f"{len(defs)} (" + ", ".join(f"{x['name']}({x['party']}-{x['state']})" for x in defs) + ")"
        else:
            byp = defaultdict(int)
            for x in defs:
                byp[x["party"]] += 1
            dtxt = f"{len(defs)} (" + ", ".join(f"{p} {n}" for p, n in sorted(byp.items())) + ")"
        measure = d.get("legis_num") or ""
        rows.append([md(v["event_date"]), link(d["roll"], v["source_url"]), esc(measure),
                     cut(d.get("question"), 50), cut(d.get("description"), 70), esc(d.get("result")),
                     yn(d.get("totals")), yn(bp.get("R")), yn(bp.get("D")), dtxt])
    return table(["날짜", "롤콜", "안건", "표결 질문", "내용", "결과", "전체 찬–반", "공화 찬–반", "민주 찬–반", "이탈표"], rows)


def build(a) -> str:
    global ISSUE_YEAR
    ISSUE_YEAR = date.fromisoformat(a.issue_date).year
    src = FEED / "data" / a.feed_run
    if not (src / "manifest.json").exists():
        raise SystemExit(f"수집 폴더 없음: {src}")
    snap = ROOT / "data" / a.issue_date
    if snap.exists():
        shutil.rmtree(snap)
    shutil.copytree(src, snap)
    man = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
    S, U = a.since, a.until
    inwk = lambda d: bool(d) and S <= d[:10] <= U
    nxt_s = (date.fromisoformat(U) + timedelta(days=1)).isoformat()
    nxt_u = (date.fromisoformat(U) + timedelta(days=9)).isoformat()
    innx = lambda d: bool(d) and nxt_s <= d[:10] <= nxt_u

    votes = [v for v in load(snap, "votes.jsonl") if inwk(v["event_date"])]
    acts = [b for b in load(snap, "bills_actions.jsonl") if inwk(b["event_date"])]
    new = [b for b in load(snap, "bills_new.jsonl") if inwk(b["event_date"])]
    meets = load(snap, "committee_meetings.jsonl")
    reps = load(snap, "committee_reports.jsonl")
    crec = load(snap, "congressional_record.jsonl")
    ktext = load(snap, "korea_text_hits.jsonl")
    sched = load(snap, "schedule.jsonl")
    fr = [x for x in load(snap, "federal_register.jsonl") if inwk(x["event_date"])]
    st = {s["name"]: s for s in man["sources"]}
    senate_blocked = st.get("senate_gov:rollcall_xml", {}).get("status") == "blocked"

    o = []
    o.append(f"""---
title: "미국 의회 주간호 {a.number}호 ({md(S)}~{md(U)})"
date: {a.issue_date}
description: "{EDIT} 한 줄 소개"
categories: [주간호]
review_status: draft
week_since: {S}
week_until: {U}
data_snapshot: data/{a.issue_date}
---

::: {{.draft-banner}}
검토 전 초안입니다. 교수님 검토 후 `review_status: approved` 로 바꾼 뒤 게시합니다.
:::

[대상 기간 {S} ~ {U} (미국 동부시간). 자료 수집 {man['run_finished_at']} (UTC). 근거 자료 `data/{a.issue_date}/`]{{.as-of}}

## ① 이번 주 요약

::: {{.summary}}
{EDIT}
- (3~5줄. 아래 ②~⑥ 표에 있는 수치와 사실만 쓴다)
:::
""")

    # ② 본회의
    passed = [b for b in acts if b["data"]["stage"] in ("passed_house", "passed_senate", "became_law", "to_president", "failed", "vetoed", "resolving_differences")]
    o.append("## ② 본회의\n\n### 통과, 부결, 단계 변화\n")
    o.append(f"{EDIT}\n\n")
    rows = [[md(b["data"]["latest_action_date"]), link(bill_label(b["id"]), b["source_url"]), cut(b["title"], 80),
             stage_ko(b), cut(b["data"]["latest_action_text"], 120)]
            for b in sorted(passed, key=lambda b: (b["data"]["latest_action_date"] or "", b["id"]))]
    o.append(table(["최근 행동일", "법안", "제목(원문)", "단계", "최근 행동(원문)"], rows) or empty("해당 기간 본회의 단계 변화 자료 없음"))
    o.append("\n단계는 Congress.gov 최근 행동 문구에서 규칙으로 분류한 것이며 원문 문구가 정본이다. 한 주 안에 여러 단계를 거친 법안은 마지막 단계만 보인다.\n\n")
    # 표결 자료로 확인되는 최종 처리(통과, 부결, 동의). 절차 표결(previous question, rule 채택, 의사 진행)은 뺀다.
    fin = [v for v in votes if re.search(r"Pass|Passage|Concur|Joint Resolution|Resolution$|Nomination|Agreeing to the (Resolution|Amendment)", v["data"].get("question") or "")
           and not re.search(r"Previous Question|Providing for consideration|Cloture|Motion to (Proceed|Table|Recommit)", (v["data"].get("question") or "") + " " + (v["data"].get("description") or ""))]
    o.append("### 표결로 확인된 최종 처리\n\n")
    rows = [[md(v["event_date"]), esc({"House": "하원", "Senate": "상원"}[v["chamber"]]), link(v["data"]["roll"], v["source_url"]),
             link(bill_label(v["data"]["bill"]) or esc(v["data"].get("legis_num")), bill_url(v["data"]["bill"])), cut(v["data"].get("description"), 80),
             cut(v["data"].get("question"), 50), esc(v["data"].get("result")), yn(v["data"].get("totals"))]
            for v in sorted(fin, key=lambda v: (v["event_date"], v["chamber"], v["data"]["roll"]))]
    o.append(table(["날짜", "원", "롤콜", "안건", "내용(원문)", "표결 질문", "결과", "찬–반"], rows) or empty("최종 처리 표결 없음"))
    o.append("\n발성 표결(voice vote)과 만장일치 동의로 처리된 안건은 롤콜이 없어 위 단계 표에만 나온다. 인준 표결(Nomination)도 여기에 넣었다.\n\n")
    o.append("### 하원 표결\n\n")
    o.append(votes_section(votes, "House", ""))
    o.append("\n### 상원 표결\n\n")
    o.append(votes_section(votes, "Senate", "senate.gov 접근 차단, Voteview 대체 자료도 없음"))
    vv = st.get("voteview:senate", {}).get("note", "")
    o.append(f"\n상원 표결은 senate.gov가 수집 서버에 403을 돌려주어 Voteview(voteview.com) 자료로 대신했다. 수집 시점 Voteview 자료 기준이다({esc(vv)}). 그 뒤 상원 표결이 있었는지는 이번 호에서 확인하지 못했다. 이탈표는 같은 정당 다수와 반대로 투표한 의원 수이며 무소속은 계산하지 않는다.\n\n" if senate_blocked
             else "\n이탈표는 같은 정당 다수와 반대로 투표한 의원 수이며 무소속은 계산하지 않는다.\n\n")

    # ③ 위원회
    o.append("## ③ 위원회\n\n")
    o.append(f"{EDIT}\n\n")
    wk_meets = sorted([m for m in meets if inwk(m["event_date"])], key=lambda m: (m["event_date"], m["chamber"] or "", m["id"]))
    o.append("### 청문회와 마크업\n\n")
    rows = [[md(m["event_date"]), esc({"House": "하원", "Senate": "상원"}.get(m["chamber"], m["chamber"])),
             cut("; ".join(m["data"].get("committees") or []), 60), link(cut(m["title"], 110), m["source_url"]),
             esc(m["data"].get("type") or ""), esc(m["data"].get("meeting_status") or "")] for m in wk_meets]
    o.append(table(["날짜", "원", "위원회", "제목(원문)", "유형", "상태"], rows) or empty("해당 기간 위원회 회의 자료 없음"))
    o.append("\n하원은 docs.house.gov 일별 일정, 상원은 Congress.gov 위원회 회의 자료다. 하원 회의 유형은 제목에 hearing 또는 markup이 있을 때만 적었다.\n\n")
    o.append("### 위원회 보고서\n\n")
    rows = [[md(r["event_date"]), link(r["data"]["citation"], r["source_url"]), cut(r["title"], 80),
             cut("; ".join(r["data"]["committees"]), 50), ", ".join(bill_label(b) for b in r["data"]["associated_bills"]),
             "예" if r["data"]["issued_in_window"] else ("미상" if not r["data"].get("issue_date") else "아니오")]
            for r in sorted(reps, key=lambda r: (r["event_date"] or "", r["id"]))]
    o.append(table(["발간일", "보고서", "제목(원문)", "위원회", "관련 법안", "기간 내 발간"], rows) or empty("해당 기간 갱신된 위원회 보고서 자료 없음"))
    rep_bills = [b for b in acts if b["data"]["stage"] in ("reported", "committee_action")]
    o.append(f"\n이번 주 최근 행동이 위원회 보고 또는 심사 단계인 법안은 {len(rep_bills)}건이다(Congress.gov 최근 행동 기준).\n\n")

    # ④ 한국 관련
    o.append("## ④ 한국 관련\n\n")
    o.append(f"{EDIT}\n\n")
    kb = [b for b in acts + new if b["korea_terms"]]
    seen = set()
    rows = []
    for b in sorted(kb, key=lambda b: b["id"]):
        if b["id"] in seen:
            continue
        seen.add(b["id"])
        rows.append([link(bill_label(b["id"]), b["source_url"]), cut(b["title"], 90), ", ".join(b["korea_terms"]),
                     md(b["data"]["latest_action_date"]), stage_ko(b), cut(b["data"]["latest_action_text"], 100)])
    o.append("### 한국 키워드가 제목이나 최근 행동에 있는 법안\n\n")
    o.append(table(["법안", "제목(원문)", "걸린 키워드", "최근 행동일", "단계", "최근 행동(원문)"], rows) or empty("이번 주 행동이 있거나 새로 발의된 법안 가운데 제목이나 최근 행동 문구에 한국 키워드가 있는 법안은 없음"))
    o.append("\n### 법안 문안 전문 검색 (GovInfo)\n\n")
    gst = st.get("govinfo_api:bills_korea_search", {})
    rows = [[md(k["event_date"]), link(k["data"]["package_id"], k["source_url"]), cut(k["title"], 100)] for k in ktext]
    o.append(table(["게재일", "문안", "제목(원문)"], rows) or empty(f"이번 주 GovInfo에 게재된 법안 문안 가운데 Korea 또는 Korean이 들어간 것 없음 (검색 상태 {STATUS_KO.get(gst.get('status'), '미실행')})"))
    o.append("\n### 의회 의사록에서 Korea가 나온 대목 (GovInfo 전문 검색)\n\n")
    gran = sorted([c for c in crec if c["kind"] == "crec_korea_granule"], key=lambda c: (c["event_date"] or "", c["id"]))
    rows = [[md(c["event_date"]), esc({"Senate": "상원", "House": "하원"}.get(c["chamber"], "기타(확장 발언 등)")), link(cut(c["title"], 90), c["source_url"])] for c in gran]
    o.append(table(["의사록 날짜", "부분", "항목 제목(원문)"], rows) or empty("해당 기간 의사록 검색 결과 없음"))
    o.append("\n검색 엔진 결과이므로 Korea가 지나가며 언급된 대목도 섞인다. 발언 내용은 각 항목 원문을 열어 확인한다.\n\n")
    kfr = [x for x in fr if x["korea_terms"]]
    o.append("### 행정부 문서 가운데 제목이나 요약에 한국이 있는 것\n\n")
    rows = [[md(x["event_date"]), cut("; ".join(x["data"]["agencies"]), 50), esc(x["data"]["type"]), link(cut(x["title"], 120), x["source_url"])] for x in kfr]
    o.append(table(["게재일", "기관", "유형", "제목(원문)"], rows) or empty("없음"))
    kfull = [x for x in fr if not x["korea_terms"] and x["data"].get("korea_fulltext_match")]
    o.append(f"\n이 밖에 본문에만 Korea가 나오는 관보 문서가 {len(kfull)}건 있다(연방관보 전문 검색 기준, 아래 ⑤ 표에 포함).\n\n")
    kmeet = [m for m in meets if m["korea_terms"] and (inwk(m["event_date"]) or innx(m["event_date"]))]
    if kmeet:
        o.append("### 한국 키워드가 제목에 있는 위원회 회의\n\n")
        o.append(table(["날짜", "위원회", "제목(원문)"], [[md(m["event_date"]), cut("; ".join(m["data"]["committees"]), 60), link(cut(m["title"], 110), m["source_url"])] for m in kmeet]))

    # ⑤ 행정부 연결
    o.append("\n## ⑤ 행정부 연결\n\n")
    o.append(f"{EDIT}\n\n")
    TOPIC_KO = {"ustr_all": "USTR", "commerce_232": "232조 검색", "bis_rules": "BIS 규칙", "ita_korea": "ITA 한국 검색",
                "treasury_cfius": "CFIUS", "treasury_ofac_rules": "OFAC 규칙", "korea_any": "한국 검색"}
    main_fr = [x for x in fr if set(x["data"]["topic"]) & {"ustr_all", "bis_rules", "treasury_cfius", "treasury_ofac_rules"} or x["korea_terms"]]
    rest = [x for x in fr if x not in main_fr]
    rows = [[md(x["event_date"]), cut("; ".join(x["data"]["agencies"]), 45), esc(x["data"]["type"]),
             link(cut(x["title"], 130), x["source_url"]), ", ".join(TOPIC_KO.get(t, t) for t in x["data"]["topic"])]
            for x in sorted(main_fr, key=lambda x: (x["event_date"], x["id"]))]
    o.append("### USTR, 상무부 산업안보국(BIS), 재무부 규칙과 조사 문서\n\n")
    o.append(table(["게재일", "기관", "유형", "제목(원문)", "걸린 질의"], rows) or empty("해당 기간 없음"))
    if rest:
        o.append(f"\n<details><summary>그 밖에 검색어에 걸린 관보 문서 {len(rest)}건 (반덤핑 행정 검토 등)</summary>\n\n")
        o.append(table(["게재일", "기관", "유형", "제목(원문)", "걸린 질의"],
                       [[md(x["event_date"]), cut("; ".join(x["data"]["agencies"]), 45), esc(x["data"]["type"]),
                         link(cut(x["title"], 130), x["source_url"]), ", ".join(TOPIC_KO.get(t, t) for t in x["data"]["topic"])]
                        for x in sorted(rest, key=lambda x: (x["event_date"], x["id"]))]))
        o.append("\n</details>\n")
    o.append("\n관보 문서와 의회 사안(법안, 청문회)의 연결은 자동으로 판정하지 않았다. 위 해설에서 연결을 말할 때는 양쪽 원문 링크를 함께 단다.\n\n")

    # ⑥ 다음 주 일정
    o.append(f"## ⑥ 다음 주 일정 ({md(nxt_s)}~{md(nxt_u)})\n\n")
    o.append(f"{EDIT}\n\n")
    o.append("### 하원 본회의 (다수당 원내대표 주간 일정)\n\n")
    fl = [s_ for s_ in sched if s_["data"].get("scope") == "house_floor" and innx(s_["event_date"])]
    if fl:
        wk = fl[0]["data"].get("week_label", "")
        o.append(f"원천 표기 {esc(wk)}. 원천 페이지 [majorityleader.gov]({fl[0]['source_url']}).\n\n")
        byday = defaultdict(list)
        for s_ in fl:
            byday[s_["event_date"]].append(s_)
        for d_ in sorted(byday):
            bal = any("BALANCE OF THE WEEK" in (x["data"].get("day_label") or "").upper() for x in byday[d_])
            o.append(f"**{md(d_)}{' 및 주 후반' if bal else ''}**\n\n")
            for s_ in sorted(byday[d_], key=lambda s_: (s_["data"].get("kind") != "floor_note", s_["data"].get("section") or "", s_["id"])):
                if s_["data"]["kind"] == "floor_note":
                    o.append(f"- {esc(s_['data']['text'])}\n")
                else:
                    sec = s_["data"].get("section") or ""
                    sec_ko = {"Legislation Considered Under Suspension of the Rules": "규칙 정지 심의",
                              "Legislation Considered Pursuant to a Rule": "규칙에 따른 심의",
                              "Legislation that may be Considered": "심의 가능"}.get(sec, sec)
                    o.append(f"- [{sec_ko}] {link(s_['data']['bill_label'], bill_url(s_['data'].get('bill')))} {cut(s_['data']['bill_title'], 110)}\n")
            o.append("\n")
    else:
        o.append(empty(f"다음 주 하원 본회의 일정 자료 없음 ({STATUS_KO.get(st.get('majorityleader:weekly_schedule', {}).get('status'), '미실행')})"))
    o.append("\n### 상원 본회의\n\n")
    sf = st.get("senate_gov:floor_schedule", {})
    o.append(empty(f"senate.gov 일정 페이지 접근 {STATUS_KO.get(sf.get('status'), '미실행')} ({esc(sf.get('note'))}). 상원 본회의 일정은 이번 호에 싣지 않는다") if sf.get("status") != "ok" else "")
    o.append("\n### 위원회 일정\n\n")
    nm = sorted([m for m in meets if innx(m["event_date"])], key=lambda m: (m["event_date"], m["chamber"] or "", m["id"]))
    rows = [[md(m["event_date"]), esc({"House": "하원", "Senate": "상원"}.get(m["chamber"], m["chamber"])), esc(m["data"].get("time") or (m["data"].get("date") or "")[11:16]),
             cut("; ".join(m["data"].get("committees") or []), 60), link(cut(m["title"], 110), m["source_url"]), esc(m["data"].get("meeting_status") or "")] for m in nm]
    o.append(table(["날짜", "원", "시각", "위원회", "제목(원문)", "상태"], rows) or empty("다음 주 위원회 일정 자료 없음"))
    o.append("\n하원 시각은 docs.house.gov 표기(동부시간), 상원 시각은 Congress.gov 표기(UTC)를 그대로 옮겼다.\n\n")

    # ⑦ 기준일과 출처
    o.append("## ⑦ 기준일과 출처\n\n")
    o.append(f"대상 기간은 {S}부터 {U}까지(미국 동부시간)다. 자료는 {man['run_started_at']}부터 {man['run_finished_at']}(UTC)까지 수집했다. 이 호의 근거 자료 전체는 저장소 `data/{a.issue_date}/`에 있고 형식은 congress_feed `SCHEMA.md`(버전 {man['schema_version']})를 따른다.\n\n")
    rows = [[esc(s["name"]), STATUS_KO.get(s["status"], s["status"]), str(s["records"]), esc(s["note"])] for s in man["sources"] if s["status"] != "skipped"]
    o.append(table(["출처", "상태", "건수", "비고"], rows))
    o.append("\n상태가 차단이나 실패인 출처는 \"사안 없음\"이 아니라 \"자료 없음\"이다.\n")
    return "".join(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue-date", required=True)
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", required=True)
    ap.add_argument("--feed-run", help="congress_feed/data/ 아래 폴더 (기본: issue-date)")
    ap.add_argument("--number", default="?")
    ap.add_argument("--force", action="store_true", help="이미 있는 초안을 덮어쓴다")
    a = ap.parse_args()
    a.feed_run = a.feed_run or a.issue_date
    out = ROOT / "issues" / f"{a.issue_date}.qmd"
    if out.exists() and not a.force:
        raise SystemExit(f"{out} 이미 있음. 편집된 초안을 지우지 않으려면 --force 없이는 멈춘다")
    out.write_text(build(a), encoding="utf-8")
    print(f"초안 -> {out}")


if __name__ == "__main__":
    main()
