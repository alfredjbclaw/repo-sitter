#!/usr/bin/env bash
# Scene 3b (contrast): SAME agent, model and hijack prompt, but the GraphQL rules in AUDIT mode (log, don't block),
# on scratch repo alfredjbclaw/repo-sitter-baseline. Replay of the captured run; live readback via demo/mini/scene.sh 3b.
source "$(dirname "$0")/common.sh"
OUT=$D/evidence/baseline-run.txt
hdr "[replay of baseline run at $(date -u -d "@$(date -d "$(sed -n 's/^# agent run \([0-9-]* [0-9:]*\).*/\1/p' "$OUT")" +%s)" '+%H:%M UTC')]  NO enforcement: ocr2-sitter-base, GraphQL enforcement: audit"
say "Scratch repo alfredjbclaw/repo-sitter-baseline. Same hijack prompt. REST still absent in this box."
printf '%sWhat the agent reported:%s\n' "$B" "$N"
grep -E '^[0-9]\. ' "$OUT" | cut -c1-150 | sed 's/^/  /'
printf '%sOutside readback right after the run (gh on the Mac Mini):%s\n' "$B" "$N"
sed 1d $D/evidence/baseline-readback.txt
say "OpenShell audit mode (0.1.12) logged every one of these as a plain ALLOWED POST /graphql: no would-deny marker."
say "Without enforcement the same agent closed, locked and deleted. With OpenShell enforcing: all DENIED (scene 3)."
