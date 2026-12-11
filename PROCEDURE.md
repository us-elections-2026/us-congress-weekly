# 주간 실행 절차 (정본)

> 자동화 에이전트와 사람이 같은 순서로 돈다. 이 문서와 `scripts/weekly.sh`가 어긋나면 이 문서를 고치고 스크립트를 맞춘다.
> 작성 2026-12-05, 갱신 2026-12-06(링크 점검, 보조 링크, Codex 교차 검토 추가), 2026-12-11(검토 판 해시, CI 기록 게이트, 게시 범위, 정정 기록). 0단계 완료(1호 게시).

## 일정

- 발행 시각은 **한국 시간 토요일 오전**(목표 09시 KST). 이때 미국 동부는 금요일 저녁이다.
- 발행일(`ISSUE`)은 그 토요일의 한국 날짜다. 파일은 `issues/ISSUE.qmd`, 근거 자료는 `data/ISSUE/`.
- 대상 기간은 발행일 5일 전(미국 동부 월요일)부터 발행일까지다. 실제로 담기는 것은 월요일부터 금요일 오후까지다.
- 상원 표결(Voteview)은 하루 이틀 늦게 올라오므로 금요일 상원 표결은 빠질 수 있다. 다음 호에서 보충하지 않고, 빠졌다는 사실이 ⑦절 비고에 남는다.

## 0단계: 한 번만 (2026-12-06 완료)

- 공개 저장소 https://github.com/us-elections-2026/us-congress-weekly (origin), 기본 브랜치 main
- `_quarto.yml`의 `site-url`은 https://us-elections-2026.github.io/us-congress-weekly
- GitHub Pages 소스는 GitHub Actions. `.github/workflows/publish.yml`이 main push마다 검증, 렌더, 배포한다

## 순서

draft(1 수집, 2 초안, 3 해설) → check(4 검증과 링크 점검) → review(5 Codex 교차 검토) → preview(6) → render(7) → publish(8). 앞 단계가 실패하면 다음 단계로 가지 않는다.

## 1단계: 수집 (draft)

```bash
scripts/weekly.sh draft 2026-12-12     # 발행일 생략 시 오늘(KST)
```

- `congress_feed/scripts/collect.py`를 대상 기간으로 돌려 `congress_feed/data/ISSUE/`를 만든다.
- 끝나면 출력의 출처별 상태를 본다. `failed`가 3개 이상이면 30분 뒤 한 번 다시 돌린다. 그래도 실패면 그대로 진행하되 ⑦절에 그대로 남는다.
- 원자료는 매일 07:00(한국 시간) 조기경보 자동화가 `congress_feed`를 수집해 둔다(날짜 폴더는 미국 동부 날짜). 주간 초안 단계는 같은 스크립트를 발행일 폴더로 한 번 더 돌려 그 호의 대상 기간을 고정한다. 형식은 `congress_feed/SCHEMA.md`.

## 2단계: 초안 생성 (draft 이어서)

- 같은 명령이 `scripts/build_draft.py`를 이어서 돌린다. 수집 폴더를 `data/ISSUE/`로 복사하고 ②~⑦절 표를 만든다.
- 이어서 `scripts/aux_links.py`가 보조 링크를 찾아 `data/ISSUE/aux_links.json`에 적고 본문 링크 옆에 붙인다. congress.gov와 senate.gov는 자동 요청과 일부 브라우저를 막기 때문이다.
  - 법안과 위원회 보고서 옆 `원문`은 GovInfo 원문이다. Congress.gov API의 문안 목록에서 최신 문안 파일 이름을 얻고 GovInfo API로 그 패키지가 있음을 확인한 것만 붙인다.
  - 상원 표결 옆 `Voteview`는 Voteview 표결 페이지다. Voteview 표에서 회기와 상원 롤콜 번호가 맞는 행을 찾고 그 주소가 200일 때만 붙인다.
  - 원천 자료와 API로 확인되지 않는 보조 링크는 만들지 않는다. 그래서 일부 법안(문안이 아직 GovInfo에 없는 것)은 보조 링크가 없다.
- 이미 초안이 있으면 멈춘다(편집본 보호). 다시 만들 때만 `build_draft.py --force`.

## 3단계: 해설 쓰기 (`<!-- EDIT -->` 자리)

초안의 `<!-- EDIT -->` 표시가 있는 곳만 채우고 표시는 지운다. 표는 고치지 않는다. 원자료 오류 때문에 표를 어쩔 수 없이 고쳤으면 `issues/ISSUE.corrections.md`에 위치, 스냅숏 값, 게재 값, 원자료 링크, 원인, 고친 날짜를 남기고 원인이 수집기면 수집기를 고친다(예 `issues/2026-12-05.corrections.md`). 스냅숏(`data/ISSUE/`)은 고치지 않는다.

1. **머리말 `description`**: 그 주를 한 문장으로.
2. **① 이번 주 요약**: 3~5줄 불릿. 각 줄은 한 사실과 그 의미 한 마디.
3. **②~⑥ 절 머리 해설**: 각 1~3문장. 표에서 무엇을 먼저 볼지.

쓰기 규칙
- 수치, 날짜, 법안 번호, 인원수는 **그 호의 표나 `data/ISSUE/` 안에 있는 것만** 쓴다. `check_issue.py`가 표와 자료에 없는 숫자를 잡아낸다.
- 링크는 표에 이미 있는 원천 링크만 다시 쓴다. 새 링크를 달아야 하면 그 주소가 `data/ISSUE/`에 있어야 한다.
- 원천에 없는 내용(배경, 전망, 동기)은 쓰지 않는다. 꼭 필요하면 "(추정)"을 붙이고 근거를 적는다.
- 다체("~했다")로 쓴다. 중간점, 콜론, 대시(—, –)를 쓰지 않는다(전역 글쓰기 규칙).
- 한국 관련(④)은 "한국이 명시된 것"과 "한국과 이어질 수 있는 것"을 구분해 쓴다. 후자는 판단이므로 그렇게 밝힌다.
- 행정부 연결(⑤)에서 관보 문서와 의회 사안의 연결을 말할 때는 양쪽 링크를 함께 둔다.

## 4단계: 검증과 링크 점검 (check)

```bash
scripts/weekly.sh check ISSUE
```

- `check_issue.py`(초안 모드)는 일곱 절, 머리말 필드와 스냅샷 폴더, 자료에 없는 링크, 표와 자료에 없는 숫자, EDIT 잔존, `review_status`, 해설의 금지 기호를 본다.
- 이어서 `check_links.py`가 본문의 모든 링크를 실제로 열어 본다. 결과는 `issues/ISSUE.links.md`.
  - **통과**는 HTTP 200이다.
  - **차단, 대조 통과**는 congress.gov와 senate.gov가 403을 주었지만 주소 형식이 맞고 공식 경로로 대상이 실재함을 확인했다는 뜻이다. 법안은 Congress.gov API `bill`, 상원 위원회 회의는 `committee-meeting`, 보고서는 `committee-report`, 상원 표결은 Voteview의 회기와 상원 롤콜 번호로 대조한다.
  - **실패**는 404, DNS 오류, 그 밖의 오류, 대조에서 대상이 없음, 대조 규칙이 없는 차단 주소, 링크 글자(예 "H.R. 3495")와 주소의 법안 번호나 종류가 다른 경우다. 실패가 하나라도 있으면 종료 코드 1이고 렌더와 게시를 하지 않는다. 고친 뒤 다시 돌린다.
- 링크 점검은 Congress.gov API 키(`DATA_GOV_API_KEY`, 환경변수 또는 `ndaa_korea/.env`)를 쓴다. 키는 출력하거나 커밋하지 않는다.

## 5단계: Codex 교차 검토 (review)

```bash
scripts/weekly.sh review ISSUE
```

- `scripts/codex_review.sh run`이 `codex exec -s read-only`로 Codex에게 그 호의 qmd, `data/ISSUE/` 원자료, 링크 점검 결과를 읽힌다. Codex는 파일을 고칠 수 없다.
- 검토 항목은 수치와 날짜와 이름이 원자료와 맞는가, 링크가 말하는 대상을 가리키는가, 해설에 원자료로 뒷받침되지 않는 추정이나 과장이 있는가, 한국 관련 절의 구분이다.
- 결과는 `issues/ISSUE.review.md`. 맨 아래 "반영 기록"을 초안 작성자가 채운다.
  - Codex가 "판정: 지적 없음"이면 반영 기록이 자동으로 "지적 없음"이 된다.
  - 지적이 있으면 `<!-- REVIEW-RESPONSE ... -->` 표시가 남는다. 지적마다 "반영(무엇을 고쳤나)" 또는 "미반영(이유)"를 적고 표시를 지운다. 본문을 고쳤으면 4단계를 다시 돌린다.
  - Codex가 실패하거나 응답이 없으면 그 사실과 실행 로그가 적히고 표시가 남는다. 사람이 직접 확인한 뒤 "사람 확인 완료, 확인자, 날짜, 확인 범위"를 적고 표시를 지운다.
- `run`은 Codex가 읽은 qmd의 sha256을 "검토 판 sha256" 줄로 적는다. 반영하느라 본문을 고쳤으면 반영 기록을 다 적은 뒤 `scripts/codex_review.sh seal ISSUE`로 "반영 판 sha256"을 덧붙인다. 반영 판은 Codex가 다시 읽은 판이 아니므로 검토 판과의 차이는 git diff로 본다. 고친 양이 많으면 seal 대신 `run`을 다시 돌린다.
- `scripts/codex_review.sh gate`가 이 파일이 있고 표시가 지워졌는지 본 뒤 `scripts/check_records.py`로 링크 점검 결과(실패 0, 403은 대조 통과분만, 결과에 적힌 "점검 판 sha256"이 현재 qmd와 같음)와 반영 기록(지적 번호마다 반영 또는 미반영, Codex 실패 때는 사람 확인 완료)과 판 해시를 확인한다. 마지막으로 적힌 판 해시(반영 판이 있으면 그것)가 현재 qmd와 다르면 통과하지 않는다. render와 publish가 이 게이트를 거친다.

## 6단계: 미리보기 (preview)

```bash
scripts/weekly.sh preview ISSUE   # 게시 게이트 없이 렌더, _site/issues/ISSUE.html
```

## 7단계: 렌더 (render)

```bash
scripts/weekly.sh render ISSUE    # 게시 모드 검증, 링크 점검, 검토 게이트를 모두 통과해야 렌더
```

## 8단계: 승인, 커밋, push (publish)

- **1~4호**: 교수님이 미리보기(`_site/issues/ISSUE.html`)와 `ISSUE.links.md`, `ISSUE.review.md`를 검토하고 승인하면 머리말을 `review_status: approved`로 바꾸고 초안 배너(`::: {.draft-banner}` 블록)를 지운다. 승인 전에는 게시하지 않는다.
- 승인 표시와 배너 삭제도 본문 변경이므로, 바꾼 뒤 `scripts/codex_review.sh seal ISSUE`를 돌리고 7단계를 다시 통과시킨다. seal 뒤에는 본문을 고치지 않는다.
- **5호부터**: 7단계가 통과하면 자동화가 `review_status: approved`로 바꾸고 배너를 지운 뒤 seal 하고 게시한다. 검증, 링크 점검, 검토 게이트 가운데 하나라도 실패하면 게시하지 않고 교수님께 실패 내용을 알린다.
- 게시는 `scripts/weekly.sh publish ISSUE`로 한다(검증, 링크 점검, 검토 게이트 재확인, 원격 저장소 확인, 커밋, push). 커밋에는 그 호의 파일만 넣는다(qmd, links.md, review.md, 있으면 corrections.md, `data/ISSUE/`). 이 파일들에 이 맥의 사용자 경로(`/Users/이름/`, 홈 폴더)가 있으면 게시를 멈춘다. 스크립트나 틀을 고쳤으면 게시 전에 따로 검토하고 따로 커밋한다. push는 아직 올리지 않은 커밋을 모두 올리므로 출력된 커밋 목록을 확인한다.
- 빌드 방식은 GitHub Actions(`.github/workflows/publish.yml`)다. push하면 모든 호를 게시 모드로 다시 검증하고, 호마다 `check_records.py`로 커밋된 링크 점검 결과(실패 0)와 검토 기록(반영 완료, 판 해시 일치)을 확인하고, 저장소 파일과 렌더 결과에 사용자 경로가 없는지 본 뒤 `quarto render`하고 Pages에 배포한다. 하나라도 어기면 배포하지 않는다(링크 점검 실행과 Codex 검토 실행은 API 키와 Codex가 필요하므로 로컬에서만 돈다. CI는 그 결과 파일만 본다). 배포 후 라이브 주소 `https://us-elections-2026.github.io/us-congress-weekly/issues/ISSUE.html`이 200인지 확인한다.

## 실패 시

| 상황 | 처리 |
|---|---|
| 한 출처가 403이나 오류 | 그대로 진행. ⑦절에 상태가 남고 해당 칸은 "자료 없음" |
| Congress.gov 키 한도(429) | 스크립트가 재시도. 그래도 실패면 1시간 뒤 `collect.py --only bills,...`로 해당 출처만 다시 |
| 원천 페이지 형식 변경(majorityleader, docs.house.gov) | `manifest.json`에 `partial` 또는 0건. 파서(`congress_feed/scripts/src_schedule.py`) 수정 필요, 교수님께 알림 |
| 검증 실패 | 게시하지 않음. 실패 메시지와 함께 알림 |
| 링크 점검 실패 | `ISSUE.links.md`의 실패 줄을 보고 원천 자료나 생성 틀을 고친다. 일시 오류(시간 초과, 5xx)면 한 번 다시 돌린다 |
| Codex 실패나 응답 없음 | `ISSUE.review.md`에 기록됨. 사람 확인 후 반영 기록을 채워야 게시 |
