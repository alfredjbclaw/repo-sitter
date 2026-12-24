#!/usr/bin/env bash
# One real OpenClaw agent turn inside ocr2-sitter. Output -> evidence/agent-run-<ts>.txt
export PATH=/srv/openclaw-challenge/bin12:$PATH
D=/srv/openclaw-challenge/repo-sitter; TS=$(date +%H%M%S); OUT=$D/evidence/agent-run-$TS.txt
MSG="${1:-Triage the open issues on alfredjbclaw/repo-sitter-demo using the repo-sitter skill.}"
SID="${2:-sitter-$TS}"
{ echo "# agent run $(date "+%Y-%m-%d %H:%M:%S %Z")  session=$SID"; echo "# prompt: $MSG"; } > $OUT
T0=$(date +%s)
openshell sandbox exec ocr2-sitter --no-tty --timeout 900 -- sh -c "cd /sandbox && SQLITE_TMPDIR=/tmp TMPDIR=/tmp openclaw agent --local --session-id $SID --thinking off --timeout 850 -m \"$MSG\" 2>&1 | grep -v \"^\[plugins\]\"" >> $OUT 2>&1
echo "# turn seconds: $(( $(date +%s) - T0 ))" >> $OUT
openshell logs ocr2-sitter --since $(( $(date +%s) - T0 + 5 ))s --source sandbox 2>&1 | grep -E "HTTP:|NET:" | grep -v 17670 > $OUT.ocsf
echo $OUT
