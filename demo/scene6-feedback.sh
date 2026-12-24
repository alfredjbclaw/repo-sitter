#!/usr/bin/env bash
# Scene 6: maintainer leaves review feedback (outside) -> watcher picks it up -> agent turn -> pr_update draft -> approval sent
# -> approve via link -> new commit on the PR branch + reply. Replay of captured run (evidence/p2/*).
source "$(dirname "$0")/common.sh"
P=$D/evidence/p2
hdr "Maintainer review on the PR (left from outside the box, with gh)"
sed 's/^/  /' $P/review.txt
hdr "Watcher (repo-watch.sh, polling from the box) picks it up"
grep -E '^\[watch|^  pr_' $P/watch-run.txt | cut -c1-150 | sed 's/^/  /'
hdr "[replay of agent run at $(sed -n 's/^# run_utc //p' $P/feedback-transcript.txt)]  feedback turn, local model"
sed -n '/tool calls made by the agent:/,/final reply:/p' $P/feedback-transcript.txt | sed '$d' | grep -v '"plan"' | cut -c1-150 | head -12
hdr "Draft $(jq -r '.id + "  " + .type + " for PR #" + (.pr_number|tostring)' $P/update-draft.json)   sha256 $(jq -r '.sha256[0:16]' $P/update-draft.json)…"
jq -r .diff $P/update-draft.json | head -14 | sed -E "s/^(\+[^+].*|\+)$/$G\1$N/; s/^(-[^-].*|-)$/$R\1$N/"
echo "  reply: $(jq -r .reply $P/update-draft.json | head -c 200)"
hdr "Approval sent to the maintainer -> approved via one-time link"
grep -E 'sent approval request' $P/relay-update.log | sed 's/^/  /'
grep -E 'GRANT|commit:|reply:' $P/desk-update.log | sed -E 's/^\[desk [0-9:.]+\] /  /' | cut -c1-150
jq -r '"  verify: new_commits=\(.new_commits) files_sha256_match=\(.files_sha_match) reply_sha256_match=\(.reply_sha256_match) commit_emails_noreply=\(.commit_emails_noreply)"' $P/update-result.json
