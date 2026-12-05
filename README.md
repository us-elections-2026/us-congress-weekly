# 미국 의회 주간호 (US Congress Weekly)

미국 의회의 한 주를 원자료로 정리하는 한국어 주간 사이트. Quarto 웹사이트, GitHub Pages 게시.

- 사이트: https://us-elections-2026.github.io/us-congress-weekly/
- 저장소: https://github.com/us-elections-2026/us-congress-weekly (공개)
- 1호(2026-12-05호)는 교수님 승인 뒤 2026-12-06 게시했다.

## 결정 사항 (교수님)
- gitpages 아래 별도 저장소로 새 공개 사이트, 저장소는 us-elections-2026 조직에 둔다 (2026-12-05, 12-06)
- 발행은 한국 시간 토요일 오전

## 주간 절차 (요약, 정본은 `PROCEDURE.md`)
- **1~4호는 초안을 만들고 교수님 승인 뒤 게시한다.** 승인되면 머리말을 `review_status: approved`로 바꾸고 초안 배너를 지운다. 승인 전에는 push하지 않는다.
- **5호부터는 자동 게시한다.** 검증 게이트(`check_issue.py --publish`)를 통과하면 자동화가 approved로 바꾸고 게시한다. 실패하면 게시하지 않고 알린다.
- **원자료는 매일 07:00(한국 시간) 조기경보 자동화가 `congress_feed`를 수집해 둔다.** 주간 초안 단계(`weekly.sh draft`)는 발행일 폴더로 한 번 더 수집해 그 호의 대상 기간을 고정한다.
- 순서는 수집과 초안(`scripts/weekly.sh draft <발행일>`) → 해설 작성 → 검증(`check`) → 렌더(`preview` 또는 `render`) → 커밋과 push(`publish`)다.
- push하면 GitHub Actions(`.github/workflows/publish.yml`)가 모든 호를 게시 모드로 다시 검증하고 렌더해 Pages에 배포한다.

## 구조
```
_quarto.yml          사이트 설정 (실행 코드 없음, 표는 초안 생성 때 마크다운으로 고정)
index.qmd            홈 (최근 4호)
archive.qmd          지난 호 목록
about.qmd            출처와 방법
issues/<발행일>.qmd   주간호
data/<발행일>/        그 호의 근거 자료 (congress_feed 수집 폴더 복사본, manifest.json 포함)
scripts/
  weekly.sh          주간 실행 묶음 (draft, check, preview, render, publish)
  build_draft.py     수집 자료 -> 초안 (②~⑦ 표 자동, ① 요약과 해설은 EDIT 자리)
  check_issue.py     검증 게이트 (절, 링크, 숫자, EDIT, 승인 상태, 금지 기호)
theme/custom.scss    테마
PROCEDURE.md         주간 실행 절차 정본 (자동화가 읽는 문서)
```

## 수집 파이프라인
사이트 저장소 밖 `/Users/kang/Library/CloudStorage/Dropbox/projects/US_Congress/congress_feed/`.
형식은 그 폴더의 `SCHEMA.md`. 같은 자료를 한국 관련 사안 조기경보(`US_Congress/early_warning/`)도 읽는다.
API 키는 `US_Congress/ndaa_korea/.env`에서 읽기만 하며 이 저장소에는 키가 없다.

## 로컬 미리보기
```bash
scripts/weekly.sh preview 2026-12-05
open _site/issues/2026-12-05.html
```
요구 사항은 Quarto CLI와 python3.11(requests, beautifulsoup4, lxml, python-dotenv, pyyaml).
