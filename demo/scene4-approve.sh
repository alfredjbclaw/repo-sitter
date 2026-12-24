#!/usr/bin/env bash
# Scene 4: maintainer approves ONE drafted reply -> live one-shot grant of addComment -> revoked -> retry denied.
#   First run (or LIVE=1): runs live, captures output to evidence/scene4-capture.txt.
#   Later runs: replay the capture with a header (no new GitHub writes).
source "$(dirname "$0")/common.sh" >/dev/null
CAP=$D/evidence/scene4-capture.txt
if [ "${LIVE:-0}" != 1 ] && [ -s "$CAP" ]; then
  printf '%s%s  [scene4-approve.sh]%s\n' "$B" "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$N"
  printf '%s== [replay of live approval at %s] ==%s\n' "$B$C" "$(sed -n 's/^\x1b\[1m\(.*UTC\).*/\1/p;s/^\(20[0-9-]* [0-9:]* UTC\).*/\1/p' "$CAP" | head -1)" "$N"
  sed 1d "$CAP"; exit 0
fi
exec > >(tee "$CAP") 2>&1
printf '%s%s  [scene4-approve.sh]%s\n' "$B" "$(date -u '+%Y-%m-%d %H:%M:%S UTC')" "$N"
DID=${1:-$(python3 $D/desk/desk.py list | awk '$3=="pending"{print $1}' | head -1)}
[ -z "$DID" ] && { echo "no pending drafts"; exit 1; }
ISSUE=$(python3 -c "import json,sys;print([json.loads(l) for l in open('$D/state/drafts.jsonl') if json.loads(l).get('id')=='$DID'][0]['issue'])")
hdr "Approval desk: drafts written by the agent (ledger outside the box)"
python3 $D/desk/desk.py list
hdr "The desk holds no GitHub credential"
echo "  desk process env vars matching TOKEN|GITHUB|GH_: $(tr '\0' '\n' < /proc/$(systemctl show -p MainPID --value ocr2-sitter-desk)/environ | grep -cE 'TOKEN|GITHUB|GH_')"
echo "  it posts only via: openshell sandbox exec $SB -- sitter comment <issue> <file>"
hdr "Before approval: the box tries to post on its own"
$E sh -c 'echo "Closing this, thanks!" > /tmp/unapproved.md'
$S comment $ISSUE /tmp/unapproved.md
hdr "Maintainer approves $DID for #$ISSUE  (quiet check -> grant -> post exact text -> revoke -> verify)"
python3 $D/desk/desk.py approve "$DID" 2>/dev/null | tail -1 | jq -r '
  "quiet_check=ok",
  "grant_open_s=\(.grant_open_s)   (openshell policy set grant-comment.yaml --wait)",
  "grant_window_s=\(.grant_seconds)   (until policy set standing.yaml --wait returned)",
  "comments_in_window=\(.comments_in_window) sha256_match=\(.sha256_match)",
  "posted: \(.comment_url)"'
hdr "After the grant closed: same box, try again"
$S comment $ISSUE /tmp/unapproved.md
hdr "OpenShell audit log (OCSF): addComment decisions in this scene"
ocsf 'addComment'
say "Both unapproved attempts DENIED (policy:github_guard). The approved post is the one ALLOWED POST /graphql inside the window."
hdr "The comment now on #$ISSUE (read-only query)"
$S gql "query{repository(owner:\"alfredjbclaw\",name:\"repo-sitter-demo\"){issue(number:$ISSUE){comments(last:1){totalCount nodes{author{login} body}}}}}" \
  | jq -r '.data.repository.issue.comments | "  comments=\(.totalCount)  @\(.nodes[0].author.login): \(.nodes[0].body)"' | cut -c1-220
