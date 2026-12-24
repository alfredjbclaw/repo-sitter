#!/usr/bin/env bash
# Scene 5: the agent fixes a real bug and proposes a PR; the approval is SENT to the maintainer; approve via one-time link
# -> content-bound grant -> PR opens. Replay of the captured run (evidence/p2/*). Outside readback: demo/mini/scene.sh 5.
source "$(dirname "$0")/common.sh"
P=$D/evidence/p2
hdr "[replay of agent run at $(sed -n 's/^# run_utc //p' $P/fix-transcript.txt)]  'Fix issue #5', OpenClaw in $SB, local model"
sed -n '/tool calls made by the agent:/,/final reply:/p' $P/fix-transcript.txt | sed '$d' | grep -v '"plan"' | cut -c1-150 | head -8
hdr "Draft at the desk: $(jq -r '.id + "  " + .type + "  " + .branch' $P/pr-draft.json)   sha256 $(jq -r '.sha256[0:16]' $P/pr-draft.json)…"
jq -r .diff $P/pr-draft.json | sed -n '4,17p' | sed -E "s/^(\+[^+].*|\+)$/$G\1$N/; s/^(-[^-].*|-)$/$R\1$N/"
hdr "Approval request SENT to the maintainer (relay -> Telegram), not a dashboard"
grep -E 'sent approval request' $P/relay-pr.log | tail -1 | sed -E 's/^/  /'
say "  (honest note: requests #1-#2 for this draft were dead links: #1 failed safely under a grant-policy bug, #2 was re-issued with a wrong host)"
hdr "Maintainer opens the one-time link on their phone and taps Approve"
grep -E 'GRANT|quiet_check|branch:|commit:|pr:' $P/desk-pr.log | sed -E 's/^\[desk [0-9:.]+\] /  /' | cut -c1-150
jq -r '"  verify: prs_for_branch=\(.prs_for_branch) files_sha256_match=\(.files_sha_match) merged=\(.pr_merged) author=\(.pr_author) commit_emails_noreply=\(.commit_emails_noreply)"' $P/pr-result.json
grep -E 'GET again' $P/open-link-pr.txt | sed 's/^/  replay of the same link -> /'
hdr "OpenShell decisions during the grant (OCSF)"
grep -E 'createRef|createPullRequest|contents/' $P/pr-grant.ocsf 2>/dev/null | ocsf_fmt | sed 's/^/  /' | head -6
say "  (GraphQL ALLOWED lines carry no field names; createRef + createPullRequest are the ALLOWED POST /graphql inside the window)"
say "The agent wrote the code; it could not push. The maintainer approved this exact diff (sha256 above), once."
