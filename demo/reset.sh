#!/usr/bin/env bash
# Reset demo state on the GB10 side so takes can be re-recorded.
#   reset.sh               -> clean slate: all labels removed, desk ledger cleared (for a LIVE scene2)
#   reset.sh --post-triage -> clean slate, then restore the state the REAL agent run produced
#                             (its labels + its drafts, from evidence/), for re-recording scenes 3-4 after a replayed scene2
# Comments can't be deleted from the box (deleteIssueComment is denied) and the GB10 holds no token:
# run demo/mini/reset.sh on the Mac Mini, which deletes comments with gh and then calls this script.
source "$(dirname "$0")/common.sh"
hdr "reset: labels"
$S gql 'query{repository(owner:"alfredjbclaw",name:"repo-sitter-demo"){issues(first:30){nodes{number labels(first:20){nodes{name}}}}}}' \
  | jq -r '.data.repository.issues.nodes[] | select(.labels.nodes|length>0) | "\(.number) \([.labels.nodes[].name]|join(" "))"' \
  | while read -r n labels; do $S unlabel $n $labels </dev/null; done
hdr "reset: desk ledger"
python3 $D/desk/desk.py clear
$E sh -c 'rm -f /tmp/approved-*.md /tmp/unapproved.md'
if [ "${1:-}" = --post-triage ]; then
  hdr "restore: state produced by the real agent run"
  jq -r 'to_entries[] | "\(.key) \(.value|join(" "))"' $D/evidence/post-triage-labels.json | while read -r n labels; do
    [ -n "$labels" ] && $S label $n $labels </dev/null; done
  mkdir -p $D/state
  jq -c '. + {restored_from:"real agent run (evidence/agent-drafts.jsonl)"}' $D/evidence/agent-drafts.jsonl > $D/state/drafts.jsonl
  python3 $D/desk/desk.py list
fi
hdr "state"
state
