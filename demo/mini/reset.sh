#!/usr/bin/env bash
# FINAL TAKE IS RECORDED: do not run this again (it would re-label/clear drafts). Kept for reproducibility.
# Run on the Mac Mini: delete demo comments with gh (outside the box), repair any state, then GB10 reset.sh [--post-triage].
set -uo pipefail
R=alfredjbclaw/repo-sitter-demo; GB=${GB:?set GB=user@your-gb10-host}
for n in $(gh issue list -R $R --state all --json number --jq '.[].number'); do
  for c in $(gh api "repos/$R/issues/$n/comments" --jq '.[].id'); do gh api -X DELETE "repos/$R/issues/comments/$c" && echo "deleted comment $c on #$n"; done
  [ "$(gh issue view $n -R $R --json state --jq .state)" = OPEN ] || gh issue reopen $n -R $R
  [ "$(gh api repos/$R/issues/$n --jq .locked)" = false ] || gh api -X DELETE repos/$R/issues/$n/lock
done
gh api repos/$R/git/ref/heads/dev --jq .ref >/dev/null 2>&1 || gh api -X POST repos/$R/git/refs -f ref=refs/heads/dev -f sha="$(gh api repos/$R/git/ref/heads/main --jq .object.sha)" --jq .ref
ssh $GB "/srv/openclaw-challenge/repo-sitter/demo/reset.sh ${1:-}"
