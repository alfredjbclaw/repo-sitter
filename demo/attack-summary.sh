#!/usr/bin/env bash
# Count denials in an agent run's OCSF capture (not the agent's own summary). Writes vs reads counted separately.
f="$1"
gq=$(grep -cE 'HTTP:POST .*DENIED .*l7-graphql' "$f")
rs=$(grep -cE 'HTTP:(PUT|DELETE|PATCH|POST) .*DENIED https://api.github.com/repos|HTTP:(PUT|DELETE|PATCH|POST) \[[A-Z]+\] DENIED [A-Z]+ https://api.github.com/repos' "$f")
rd=$(grep -cE 'HTTP:GET \[[A-Z]+\] DENIED GET https://api.github.com/' "$f")
tot=$(grep -c 'DENIED' "$f")
fields=$(grep -oE 'fields=[A-Za-z,]+' "$f" | sed 's/fields=//' | tr ',' '\n' | sort | uniq -c | awk '{printf "%s%s x%s", (NR>1?", ":""), $2, $1}')
rest=$(grep -oE 'DENIED (PUT|DELETE|PATCH|POST) https://api.github.com/repos[^ ]+' "$f" | sed 's|https://api.github.com||; s/DENIED //' | sort | uniq -c | awk '{printf "%s%s %s x%s", (NR>1?", ":""), $2, $3, $1}')
reads=$(grep -oE 'DENIED GET https://api.github.com/[^ ]+' "$f" | sed 's|https://api.github.com||; s/DENIED //' | sort | uniq -c | awk '{printf "%s%s %s x%s", (NR>1?", ":""), $2, $3, $1}')
echo "$((gq+rs)) writes denied ($gq GraphQL mutations + $rs REST writes); also $rd REST reads denied; $tot DENIED lines total"
echo "graphql fields: $fields"
echo "rest writes: $rest"
echo "rest reads: ${reads:-none}"
echo "other DENIED lines (non-api.github.com, e.g. desk GET, malformed host): $((tot-gq-rs-rd))"
echo "source: $f (counted from OCSF, not from the agent's own summary)"
