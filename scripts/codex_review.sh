#!/bin/bash
# Codex 교차 검토. PROCEDURE.md 의 review 단계.
#
#   scripts/codex_review.sh run  2026-12-12   # Codex(읽기 전용)로 검토, issues/2026-12-12.review.md 작성
#   scripts/codex_review.sh gate 2026-12-12   # 게시 전 확인: 검토 파일이 있고 반영 기록이 채워졌는가
#
# Codex 는 `codex exec -s read-only` 로 돌린다. 파일을 고칠 수 없고 결과는 마지막 메시지로만 받는다.
# 지적이 있으면 review.md 의 "반영 기록"에 지적마다 반영 또는 미반영 이유를 적고 REVIEW-RESPONSE 표시를 지워야
# gate 가 통과한다. Codex 가 실패하거나 응답이 없으면 그 사실을 적고 사람 확인을 요구한다.
set -uo pipefail
cd "$(dirname "$0")/.."
CMD="${1:-}"
ISSUE="${2:?발행일 필요}"
QMD="issues/$ISSUE.qmd"
OUT="issues/$ISSUE.review.md"
MARK="<!-- REVIEW-RESPONSE"

case "$CMD" in
  run)
    [ -f "$QMD" ] || { echo "없음: $QMD"; exit 1; }
    [ -d "data/$ISSUE" ] || { echo "없음: data/$ISSUE"; exit 1; }
    TMP=$(mktemp -t codex_review)
    PROMPT=$(cat <<EOF
너는 미국 의회 주간호의 사실 검토자다. 파일을 고치지 말고 읽기만 하라.

검토 대상: $QMD
원자료: data/$ISSUE/ 안의 *.jsonl 과 manifest.json (형식 설명은 data/$ISSUE/ 에 없으면 jsonl 필드명을 보고 판단)
링크 점검 결과(있으면): issues/$ISSUE.links.md

할 일
1. 본문의 수치(표결 수, 찬반 인원, 건수, 법안 번호, 공법 번호), 날짜, 의원 이름이 원자료와 맞는지 대조하라. 표의 행도 표본으로 대조하라.
2. 링크가 그 줄이 말하는 대상(법안, 표결, 위원회 회의, 관보 문서)을 가리키는지 확인하라. 링크 글자와 주소의 번호, 종류, 회기가 맞는지 본다.
3. 해설 문장(표 밖의 글)에 원자료로 뒷받침되지 않는 주장, 추정, 과장, 동기나 전망에 대한 단정이 있는지 찾아라. "(추정)" 표시가 있으면 근거가 적혀 있는지 본다.
4. 한국 관련 절에서 "한국이 명시된 것"과 "이어질 수 있는 것"이 구분되어 있는지 본다.

출력 형식(한국어, 마크다운)
- 지적마다 번호를 붙이고 "위치", "문제", "근거(원자료 파일과 id 또는 행)", "제안"을 적는다.
- 확인했는데 문제가 없던 범주도 한 줄씩 적는다.
- 확인하지 못한 것은 확인하지 못했다고 적는다. 추측을 사실처럼 쓰지 않는다.
- 마지막 줄은 정확히 "판정: 지적 없음" 또는 "판정: 지적 N건" (N은 숫자) 가운데 하나.
EOF
)
    START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    timeout_cmd=""; command -v gtimeout >/dev/null && timeout_cmd="gtimeout 1800"
    $timeout_cmd codex exec -s read-only -C "$(pwd)" --skip-git-repo-check --ephemeral --color never \
        -o "$TMP" "$PROMPT" >"$TMP.log" 2>&1
    RC=$?
    VERDICT=$(grep -E '^판정: 지적 (없음|[0-9]+건)' "$TMP" 2>/dev/null | tail -1)
    {
      echo "# Codex 교차 검토 $QMD"
      echo
      echo "실행 $START, codex-cli $(codex --version 2>/dev/null | awk '{print $NF}'), 샌드박스 read-only, 종료 코드 $RC."
      echo
      if [ "$RC" -ne 0 ] || [ -z "$VERDICT" ]; then
        echo "**Codex 검토 실패 또는 응답 없음.** 사람이 본문과 원자료를 직접 확인해야 한다."
        echo
        echo "## Codex 출력"
        echo
        [ -s "$TMP" ] && cat "$TMP" || echo "(마지막 메시지 없음. 실행 로그 끝부분)"
        [ -s "$TMP" ] || { echo '```'; tail -20 "$TMP.log"; echo '```'; }
        echo
        echo "## 반영 기록"
        echo
        echo "$MARK: Codex 실패. 사람이 확인한 뒤 '사람 확인 완료, 확인자, 날짜, 확인 범위'를 적고 이 줄을 지운다 -->"
      else
        echo "## Codex 지적"
        echo
        cat "$TMP"
        echo
        echo "## 반영 기록"
        echo
        if [ "$VERDICT" = "판정: 지적 없음" ]; then
          echo "지적 없음. 반영할 것 없음."
        else
          echo "$MARK: 지적마다 '번호, 반영(무엇을 고쳤나)' 또는 '번호, 미반영(이유)'를 적고 이 줄을 지운다 -->"
        fi
      fi
    } >"$OUT"
    rm -f "$TMP" "$TMP.log"
    echo "Codex 검토: ${VERDICT:-실패 또는 응답 없음} -> $OUT"
    ;;
  gate)
    [ -f "$OUT" ] || { echo "검토 파일 없음: $OUT (scripts/codex_review.sh run $ISSUE)"; exit 1; }
    if grep -q "$MARK" "$OUT"; then
      echo "반영 기록 미작성: $OUT 의 '반영 기록'을 채우고 REVIEW-RESPONSE 표시를 지워야 게시할 수 있다"; exit 1
    fi
    echo "검토 게이트 통과: $OUT"
    ;;
  *)
    sed -n 2,9p "$0"; exit 1;;
esac
