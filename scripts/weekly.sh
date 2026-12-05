#!/bin/bash
# 주간 실행 묶음. 절차 정본은 PROCEDURE.md. 단계별로 따로 돌릴 수도 있다.
#
#   scripts/weekly.sh draft   [발행일]   # 1~2단계: 수집 -> 초안 생성 (기본 발행일: 오늘 한국 날짜)
#   scripts/weekly.sh check   [발행일]   # 3단계 뒤: 검증 게이트(초안 모드)
#   scripts/weekly.sh render  [발행일]   # 4단계: 게시 게이트 통과 후 렌더
#   scripts/weekly.sh publish [발행일]   # 5단계: 커밋과 push (원격 저장소가 있을 때만)
#
# 발행일은 한국 시간 토요일. 대상 기간은 그 직전 미국 동부 월요일~금요일.
set -euo pipefail
cd "$(dirname "$0")/.."
FEED="${CONGRESS_FEED:-/Users/kang/Library/CloudStorage/Dropbox/projects/US_Congress/congress_feed}"
PY=python3.11
CMD="${1:-}"
ISSUE="${2:-$(TZ=Asia/Seoul date +%F)}"
# 발행일(토, KST) 기준: 대상 기간은 월요일(발행일 -5)부터 발행일까지. 한국 토요일 오전은 미국 동부 금요일
# 저녁이므로 사실상 월~금이 담긴다.
UNTIL="$ISSUE"
SINCE=$($PY -c "import datetime as d;print(d.date.fromisoformat('$ISSUE')-d.timedelta(days=5))")
QMD="issues/$ISSUE.qmd"

case "$CMD" in
  draft)
    # 수집 폴더 이름은 발행일로 둔다(미국 동부로는 금요일 저녁). 같은 날 다시 돌리면 덮어쓴다.
    $PY "$FEED/scripts/collect.py" --date "$ISSUE" --since "$SINCE" --until "$UNTIL"
    N=$(( $(ls issues/*.qmd 2>/dev/null | wc -l) + 1 ))
    [ -f "$QMD" ] && { echo "이미 초안 있음: $QMD (덮어쓰려면 build_draft.py --force)"; exit 1; }
    $PY scripts/build_draft.py --issue-date "$ISSUE" --since "$SINCE" --until "$UNTIL" --number "$N"
    echo "다음: $QMD 의 <!-- EDIT --> 자리를 PROCEDURE.md 3단계 규칙대로 채운 뒤 'weekly.sh check $ISSUE'"
    ;;
  check)
    $PY scripts/check_issue.py "$QMD"
    ;;
  render)
    $PY scripts/check_issue.py "$QMD" --publish
    quarto render
    echo "미리보기: _site/issues/$ISSUE.html"
    ;;
  preview)
    # 검토용: 게시 게이트 없이 초안 모드 검증만 하고 렌더
    $PY scripts/check_issue.py "$QMD"
    quarto render
    echo "미리보기: $(pwd)/_site/issues/$ISSUE.html"
    ;;
  publish)
    $PY scripts/check_issue.py "$QMD" --publish
    git remote get-url origin >/dev/null 2>&1 || { echo "원격 저장소(origin) 없음. 게시 중단 (PROCEDURE.md 0단계)"; exit 1; }
    git add "$QMD" "data/$ISSUE" index.qmd archive.qmd about.qmd _quarto.yml theme scripts PROCEDURE.md README.md .github .gitignore
    git commit -m "주간호 $ISSUE"
    git push origin main
    ;;
  *)
    sed -n 2,9p "$0"; exit 1;;
esac
