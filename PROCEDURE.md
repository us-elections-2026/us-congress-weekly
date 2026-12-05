# 주간 실행 절차 (정본)

> 자동화 에이전트와 사람이 같은 순서로 돈다. 이 문서와 `scripts/weekly.sh`가 어긋나면 이 문서를 고치고 스크립트를 맞춘다.
> 작성 2026-12-05, 갱신 2026-12-06. 0단계 완료(1호 게시).

## 일정

- 발행 시각은 **한국 시간 토요일 오전**(목표 09시 KST). 이때 미국 동부는 금요일 저녁이다.
- 발행일(`ISSUE`)은 그 토요일의 한국 날짜다. 파일은 `issues/ISSUE.qmd`, 근거 자료는 `data/ISSUE/`.
- 대상 기간은 발행일 5일 전(미국 동부 월요일)부터 발행일까지다. 실제로 담기는 것은 월요일부터 금요일 오후까지다.
- 상원 표결(Voteview)은 하루 이틀 늦게 올라오므로 금요일 상원 표결은 빠질 수 있다. 다음 호에서 보충하지 않고, 빠졌다는 사실이 ⑦절 비고에 남는다.

## 0단계: 한 번만 (2026-12-06 완료)

- 공개 저장소 https://github.com/us-elections-2026/us-congress-weekly (origin), 기본 브랜치 main
- `_quarto.yml`의 `site-url`은 https://us-elections-2026.github.io/us-congress-weekly
- GitHub Pages 소스는 GitHub Actions. `.github/workflows/publish.yml`이 main push마다 검증, 렌더, 배포한다

## 1단계: 수집

```bash
scripts/weekly.sh draft 2026-12-12     # 발행일 생략 시 오늘(KST)
```

- `congress_feed/scripts/collect.py`를 대상 기간으로 돌려 `congress_feed/data/ISSUE/`를 만든다.
- 끝나면 출력의 출처별 상태를 본다. `failed`가 3개 이상이면 30분 뒤 한 번 다시 돌린다. 그래도 실패면 그대로 진행하되 ⑦절에 그대로 남는다.
- 원자료는 매일 07:00(한국 시간) 조기경보 자동화가 `congress_feed`를 수집해 둔다(날짜 폴더는 미국 동부 날짜). 주간 초안 단계는 같은 스크립트를 발행일 폴더로 한 번 더 돌려 그 호의 대상 기간을 고정한다. 형식은 `congress_feed/SCHEMA.md`.

## 2단계: 초안 생성

- 같은 명령이 `scripts/build_draft.py`를 이어서 돌린다. 수집 폴더를 `data/ISSUE/`로 복사하고 ②~⑦절 표를 만든다.
- 이미 초안이 있으면 멈춘다(편집본 보호). 다시 만들 때만 `build_draft.py --force`.

## 3단계: 해설 쓰기 (`<!-- EDIT -->` 자리)

초안의 `<!-- EDIT -->` 표시가 있는 곳만 채우고 표시는 지운다. 표는 고치지 않는다.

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

## 4단계: 검증과 렌더

```bash
scripts/weekly.sh check   ISSUE   # 초안 모드: EDIT 남으면 경고
scripts/weekly.sh preview ISSUE   # 검토용 렌더 (게시 게이트 없음)
scripts/weekly.sh render  ISSUE   # 게시 모드 검증 통과 후 렌더
```

`check_issue.py`가 보는 것: 일곱 절, 머리말 필드와 스냅샷 폴더, 자료에 없는 링크, 표와 자료에 없는 숫자, EDIT 잔존, `review_status`, 해설의 금지 기호. 하나라도 실패하면 렌더와 게시를 하지 않는다.

## 5단계: 승인, 커밋, push

- **1~4호**: 교수님이 미리보기(`_site/issues/ISSUE.html`)를 검토하고 승인하면 머리말을 `review_status: approved`로 바꾸고 초안 배너(`::: {.draft-banner}` 블록)를 지운다. 승인 전에는 게시하지 않는다.
- **5호부터**: 4단계 게시 모드 검증이 통과하면 자동화가 `review_status: approved`로 바꾸고 배너를 지운 뒤 게시한다. 검증이 실패하면 게시하지 않고 교수님께 실패 내용을 알린다.
- 게시: `scripts/weekly.sh publish ISSUE` (검증 재실행, 원격 저장소 확인, 커밋, push).
- 빌드 방식은 GitHub Actions(`.github/workflows/publish.yml`)다. push하면 모든 호를 게시 모드로 다시 검증한 뒤 `quarto render`하고 Pages에 배포한다. 검증이 하나라도 실패하면 배포하지 않는다. 배포 후 라이브 주소 `https://us-elections-2026.github.io/us-congress-weekly/issues/ISSUE.html`이 200인지 확인한다.

## 실패 시

| 상황 | 처리 |
|---|---|
| 한 출처가 403이나 오류 | 그대로 진행. ⑦절에 상태가 남고 해당 칸은 "자료 없음" |
| Congress.gov 키 한도(429) | 스크립트가 재시도. 그래도 실패면 1시간 뒤 `collect.py --only bills,...`로 해당 출처만 다시 |
| 원천 페이지 형식 변경(majorityleader, docs.house.gov) | `manifest.json`에 `partial` 또는 0건. 파서(`congress_feed/scripts/src_schedule.py`) 수정 필요, 교수님께 알림 |
| 검증 실패 | 게시하지 않음. 실패 메시지와 함께 알림 |
