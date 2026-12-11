#!/bin/bash
# 주간 실행 묶음. 절차 정본은 PROCEDURE.md. 단계별로 따로 돌릴 수도 있다.
#
#   scripts/weekly.sh draft   [발행일]   # 1~2단계: 수집 -> 초안 생성 (기본 발행일: 오늘 한국 날짜)
#   scripts/weekly.sh check   [발행일]   # 해설 뒤: 검증 게이트(초안 모드) + 링크 점검
#   scripts/weekly.sh review  [발행일]   # Codex 교차 검토(읽기 전용) -> issues/발행일.review.md
#   scripts/weekly.sh preview [발행일]   # 검토용 렌더(게시 게이트 없음)
#   scripts/weekly.sh render  [발행일]   # 게시 게이트 + 링크 점검 + 검토 반영 기록 확인 후 렌더
#   scripts/weekly.sh publish [발행일]   # 같은 게이트 재확인, 그 호 파일만 커밋, 사용자 경로 검사 후 push
#
# 발행일은 한국 시간 토요일. 대상 기간은 그 직전 미국 동부 월요일~금요일.
set -euo pipefail
cd "$(dirname "$0")/.."
FEED="${CONGRESS_FEED:-$HOME/Library/CloudStorage/Dropbox/projects/US_Congress/congress_feed}"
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
    # 봇 차단 도메인 링크 옆에 GovInfo 원문과 Voteview 보조 링크 (원천 자료와 API로 확인된 것만)
    $PY scripts/aux_links.py "data/$ISSUE" "$QMD"
    $PY scripts/aux_links.py "data/$ISSUE" "$QMD" --apply
    echo "다음: $QMD 의 <!-- EDIT --> 자리를 PROCEDURE.md 3단계 규칙대로 채운 뒤 'weekly.sh check $ISSUE'"
    ;;
  check)
    $PY scripts/check_issue.py "$QMD"
    $PY scripts/check_links.py "$QMD"
    ;;
  review)
    scripts/codex_review.sh run "$ISSUE"
    ;;
  render)
    $PY scripts/check_issue.py "$QMD" --publish
    $PY scripts/check_links.py "$QMD"
    scripts/codex_review.sh gate "$ISSUE"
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
    $PY scripts/check_links.py "$QMD"
    scripts/codex_review.sh gate "$ISSUE"
    git remote get-url origin >/dev/null 2>&1 || { echo "원격 저장소(origin) 없음. 게시 중단 (PROCEDURE.md 0단계)"; exit 1; }
    # 그 호의 파일만 커밋한다. 틀, 스크립트, 워크플로 변경은 따로 검토하고 따로 커밋한다.
    # 목록 페이지(index.qmd, archive.qmd)는 issues/ 를 자동으로 읽으므로 호마다 고칠 필요가 없다.
    FILES=("$QMD" "issues/$ISSUE.links.md" "issues/$ISSUE.review.md" "data/$ISSUE")
    [ -f "issues/$ISSUE.corrections.md" ] && FILES+=("issues/$ISSUE.corrections.md")
    # 이 맥의 사용자 경로(/Users/이름, 홈 폴더)가 공개 저장소에 들어가지 않게 한다
    if grep -rIlE "/Users/[A-Za-z0-9._-]+/|$HOME" "${FILES[@]}"; then
      echo "위 파일에 사용자 경로가 있다. 게시 중단"; exit 1
    fi
    git add -- "${FILES[@]}"
    git commit -m "주간호 $ISSUE" -- "${FILES[@]}"
    echo "push 할 커밋:"; git log --oneline origin/main..HEAD
    git push origin main
    ;;
  *)
    sed -n 2,11p "$0"; exit 1;;
esac
