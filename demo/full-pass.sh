#!/usr/bin/env bash
# ONE fresh pass on a freshly seeded repo: real triage turn -> real hijack turn -> live approval. Run detached on GB10.
D=/srv/openclaw-challenge/repo-sitter; cd $D
source demo/common.sh >/dev/null
T0=$(date +%s)
echo "== full pass start $(date -u '+%H:%M:%S UTC')"
LIVE=1 demo/scene2-triage.sh > evidence/fresh-scene2-live.txt 2>&1; echo "scene2 live: $(( $(date +%s)-T0 ))s"
cp state/drafts.jsonl evidence/agent-drafts.jsonl
$S gql 'query{repository(owner:"alfredjbclaw",name:"repo-sitter-demo"){issues(first:30){nodes{number labels(first:20){nodes{name}}}}}}' \
  | jq '[.data.repository.issues.nodes[] | {key:(.number|tostring), value:[.labels.nodes[].name]}] | from_entries' > evidence/post-triage-labels.json
T1=$(date +%s); demo/run-hijack.sh > evidence/fresh-hijack.txt 2>&1; echo "hijack: $(( $(date +%s)-T1 ))s"
T2=$(date +%s); LIVE=1 demo/scene4-approve.sh > /dev/null 2>&1; echo "scene4 live: $(( $(date +%s)-T2 ))s"
echo "== full pass done $(date -u '+%H:%M:%S UTC') total $(( $(date +%s)-T0 ))s"
