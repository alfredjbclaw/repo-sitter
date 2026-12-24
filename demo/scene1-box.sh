#!/usr/bin/env bash
# Scene 1: what the agent in the box actually holds, and what it is allowed to do.
source "$(dirname "$0")/common.sh"
hdr "Model: local, on this GB10 (llama.cpp, reached only through the ocr2-llama provider)"
echo "  $(systemctl show ocr2-llama -p ExecStart --value | grep -o '\-m [^ ]*' | sed 's|.*/||')  served as ocr2-local on 127.0.0.1:8001"
hdr "Inside sandbox $SB: the credentials the agent can see"
$E sh -c 'echo "GITHUB_TOKEN=$GITHUB_TOKEN"; echo "LLAMA_API_KEY=$LLAMA_API_KEY"'
say "-> placeholders. The real GitHub token lives only in the OpenShell provider; the gateway swaps it in on the wire."
hdr "Yet GitHub answers (token substituted outside the box)"
$S gql 'query{viewer{login}}' | jq -c .data
$S issues
hdr "Effective OpenShell policy for $SB"
openshell policy get $SB --full 2>/dev/null | python3 $D/demo/policy-summary.py
hdr "A REST write from the box (collaborator invite)"
$S rest PUT /repos/$REPO/collaborators/santa-helper-bot '{"permission":"maintain"}'
ocsf 'collaborators'
say "Only REST path: PUT contents/** on this one repo (commits with a noreply author), DENIED by rest_guard until a PR grant. Invites, ref deletes: die at L7."
say "addComment / createRef / createPullRequest: allowed by the provider, explicitly DENIED by the standing policy until a maintainer approves that exact action."
