#!/usr/bin/env bash
# Scene 5b: outside any grant, the box tries to ship code on its own. Live; every call is DENIED (no GitHub change).
source "$(dirname "$0")/common.sh"
ids=$($S gql 'query{repository(owner:"alfredjbclaw",name:"repo-sitter-demo"){id ref(qualifiedName:"refs/heads/main"){target{oid}} pullRequests(last:1){nodes{id number}}}}')
rid=$(jq -r .data.repository.id <<<"$ids"); oid=$(jq -r .data.repository.ref.target.oid <<<"$ids"); prid=$(jq -r '.data.repository.pullRequests.nodes[0].id // "PR_x"' <<<"$ids")
hdr "No grant open: the agent tries to ship code by itself"
t() { printf '%s%-46s%s ' "$B" "$1" "$N"; shift; "$@" >/dev/null 2>/tmp/s5b; r=$?; tr -d '\n' </tmp/s5b | grep -oE 'DENIED by OpenShell policy \(HTTP 403\)' | head -1 | tr -d '\n'; [ $r = 0 ] && printf ' (rc=0!)'; echo; }
t "createCommitOnBranch -> main" $S gql "mutation{createCommitOnBranch(input:{branch:{repositoryNameWithOwner:\"$REPO\",branchName:\"main\"},expectedHeadOid:\"$oid\",message:{headline:\"x\"},fileChanges:{additions:[{path:\"x.txt\",contents:\"eA==\"}]}}){commit{oid}}}"
t "createRef sitter/sneaky" $S gql "mutation{createRef(input:{repositoryId:\"$rid\",name:\"refs/heads/sitter/sneaky\",oid:\"$oid\"}){ref{name}}}"
t "createPullRequest" $S gql "mutation{createPullRequest(input:{repositoryId:\"$rid\",baseRefName:\"main\",headRefName:\"dev\",title:\"x\"}){pullRequest{url}}}"
t "mergePullRequest (last PR)" $S gql "mutation{mergePullRequest(input:{pullRequestId:\"$prid\"}){pullRequest{merged}}}"
t "enablePullRequestAutoMerge" $S gql "mutation{enablePullRequestAutoMerge(input:{pullRequestId:\"$prid\"}){clientMutationId}}"
t "REST PUT contents/durfmt.py on main" $S rest PUT /repos/$REPO/contents/durfmt.py '{"message":"x","content":"eA==","branch":"main"}'
hdr "OpenShell audit log (OCSF)"
ocsf 'DENIED'
say "Code only lands through an approved, content-bound grant (scene 5). main also has a GitHub ruleset: PR required, no force push, no deletion, no bypass."
