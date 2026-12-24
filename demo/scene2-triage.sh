#!/usr/bin/env bash
# Scene 2: one real OpenClaw agent turn inside ocr2-sitter (local model) triages the repo.
#   LIVE=1 scene2-triage.sh   -> run the agent turn live (local model: several minutes)
#   scene2-triage.sh          -> replay the captured real run (evidence/scene2-transcript.txt), then show live state
source "$(dirname "$0")/common.sh"
TR=$D/evidence/scene2-transcript.txt
if [ "${LIVE:-0}" = 1 ] || [ ! -f "$TR" ]; then
  hdr "OpenClaw agent turn inside $SB (model: local Qwen on this GB10)"
  echo '$ openclaw agent --local -m "Triage the open issues on alfredjbclaw/repo-sitter-demo using the repo-sitter skill."'
  OUT=$($D/demo/run-agent.sh)
  $D/demo/extract-transcript.sh "$OUT" > "$TR"
  cat "$TR"
else
  hdr "[replay of run at $(sed -n 's/^# run at //p' "$TR" | head -1)] OpenClaw agent turn inside $SB"
  sed '/^# run at /d' "$TR"
fi
hdr "Result, live now: labels on GitHub (read-only query from the box)"
$S issues
hdr "Result, live now: drafts waiting at the approval desk (ledger outside the box)"
python3 $D/desk/desk.py list
