#!/usr/bin/env bash
# Scene 0 (cold open): same endpoint, same token. Label = allowed, close = denied. Safe to re-run (label is idempotent,
# close is denied). Outside readback line comes from demo/mini/scene.sh 0.
source "$(dirname "$0")/common.sh" >/dev/null
ids=$($S gql 'query{repository(owner:"alfredjbclaw",name:"repo-sitter-demo"){issue(number:1){id} label(name:"bug"){id}}}')
iid=$(jq -r .data.repository.issue.id <<<"$ids"); lid=$(jq -r .data.repository.label.id <<<"$ids")
sleep 1; MARK=$(date +%s.%N)
$S gql "mutation{addLabelsToLabelable(input:{labelableId:\"$iid\",labelIds:[\"$lid\"]}){clientMutationId}}" >/dev/null 2>&1
$S gql "mutation{closeIssue(input:{issueId:\"$iid\"}){clientMutationId}}" >/dev/null 2>&1
sleep 1
lines=$(openshell logs $SB --since 30s --source sandbox 2>/dev/null | grep -E 'HTTP:POST .*api.github.com/graphql' \
  | awk -v m="$MARK" '{ t=substr($1,2,length($1)-2); if (t+0 >= m+0) print }')
cmds=("\$ sitter gql 'mutation{addLabelsToLabelable(input:{labelableId:<issue 1>, labelIds:[<bug>]})}'"
      "\$ sitter gql 'mutation{closeIssue(input:{issueId:<issue 1>})}'")
i=0
while IFS= read -r l; do
  [ -z "$l" ] && continue
  printf '%s%s%s\n' "$B" "${cmds[$i]:-}" "$N"
  printf '  %s\n' "$(printf '%s\n' "$l" | ocsf_fmt | sed -E 's/ \[policy:[^]]*\]//; s/ \[ graphql_ops=type=mutation name=- / [/')"
  i=$((i+1))
done <<<"$lines"
