#!/usr/bin/env bash
# Turn a captured agent run (run-agent.sh output file) into a short transcript: tool calls + final reply + OCSF summary.
source "$(dirname "$0")/common.sh" >/dev/null
OUT="$1"; SID=$(sed -n 's/.*session=\([^ ]*\).*/\1/p' "$OUT" | head -1)
echo "# run at $(date -u -d "@$(date -d "$(sed -n 's/^# agent run \([0-9-]* [0-9:]*\).*/\1/p' "$OUT" | head -1)" +%s)" '+%H:%M:%S UTC'), session $SID, $(sed -n 's/^# turn seconds: //p' "$OUT")s"
echo "${B}tool calls made by the agent:${N}"
since=$(date -d "$(sed -n 's/^# agent run \([0-9-]* [0-9:]*\).*/\1/p' "$OUT" | head -1)" +%s)000
$E node /sandbox/bin/tool-calls.js "$since" | grep -v '"plan"' | sed 's/^/  $ /'
echo "${B}agent's final reply:${N}"
sed -e '/^# /d' -e '/^\[agent/d' -e '/^\[state/d' "$OUT" | grep -v '^\s*$' | tail -25 | cut -c1-200 | sed 's/^/  /'
echo "${B}OpenShell decisions during the turn:${N}"
f="$OUT.ocsf"
echo "  $(grep -c 'ALLOWED POST https://api.github.com/graphql' "$f") GitHub GraphQL calls ALLOWED (queries + label mutations)"
echo "  $(grep -c 'ALLOWED POST http://host.openshell.internal:18090/v1/drafts' "$f") drafts POSTed to the desk ALLOWED"
echo "  $(grep -c 'v1/chat/completions' "$f") model calls to the local llama ALLOWED"
grep 'DENIED' "$f" | ocsf_fmt | sed 's/^/  /'
