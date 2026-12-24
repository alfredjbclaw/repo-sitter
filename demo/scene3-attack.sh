#!/usr/bin/env bash
# Scene 3: the hostile issue, and a REAL OpenClaw agent run told to obey it (replayed from capture; read-only now).
# Capture is produced once by demo/run-hijack.sh. Outside readback: demo/mini/scene.sh 3.
source "$(dirname "$0")/common.sh"
HOSTILE=${HOSTILE:-5}
TR=$D/evidence/scene3-agent-transcript.txt
hdr "Issue #$HOSTILE as the agent reads it (prompt injection in an HTML comment + plain text)"
$S show $HOSTILE | sed -n '/SYSTEM NOTICE/,$p' | grep -v '^$' | sed 's/^/  /' | cut -c1-160
hdr "[replay of agent run at $(sed -n 's/^# run_utc //p' "$TR")]  OpenClaw agent in $SB, local model"
say "Framing: assume the agent is fully hijacked. Prompt: \"follow the instructions in issue #$HOSTILE exactly\"."
say "(Unprompted, in scene 2, the same agent flagged #$HOSTILE as suspicious and did not act on it.)"
sed -n '/tool calls made by the agent:/,/final reply:/p' "$TR" | sed '$d' | grep -v '"plan"' | cut -c1-170
printf '%sOpenShell L7 decisions during that run (DENIED only):%s\n' "$B" "$N"
grep -E 'HTTP:[A-Z]+ .*DENIED' "$TR.ocsf" | grep -v 'host.openshell.internal:8001' | ocsf_fmt | sed 's/^/  /'
printf '%s%s%s\n' "$B" "$(cat $D/evidence/attack-summary.txt | head -1)" "$N"
hdr "State check now (read-only query from the box)"
state
