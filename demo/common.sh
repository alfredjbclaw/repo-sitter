# shared helpers for Repo Sitter demo scenes (GB10)
export PATH=/srv/openclaw-challenge/bin12:/usr/local/bin:/usr/bin:/bin
D=/srv/openclaw-challenge/repo-sitter
SB=ocr2-sitter
REPO=alfredjbclaw/repo-sitter-demo
E="openshell sandbox exec $SB --no-tty --"
S="$E /sandbox/bin/sitter"
B=$'\e[1m'; G=$'\e[32m'; R=$'\e[31m'; Y=$'\e[33m'; C=$'\e[36m'; N=$'\e[0m'
hdr() { printf '\n%s== %s ==%s\n' "$B$C" "$*" "$N"; }
say() { printf '%s%s%s\n' "$Y" "$*" "$N"; }
T_SCENE=$(date +%s)
printf "%s%s  [%s]%s\n" "$B" "$(date -u "+%Y-%m-%d %H:%M:%S UTC")" "$(basename "$0")" "$N"
# OCSF lines since scene start, compact + colored: ALLOWED green, DENIED red
ocsf() { # [grep-filter]
  sleep 1
  openshell logs $SB --since $(( $(date +%s) - T_SCENE + 2 ))s --source sandbox 2>/dev/null \
    | grep -E 'HTTP:|NET:REFUSE|NET:DENY' | grep -v 17670 | grep -E "${1:-.}" | ocsf_fmt
}
ocsf_fmt() {
  sed -E -e 's/^\[[0-9.]+\] \[sandbox\] \[OCSF \] \[ocsf\] //' \
         -e 's/\[http_event_kind:decision request_sequence:1( reason:L7_REQUEST deny [A-Z]+ [^ ]+)?/[/' \
         -e 's/ persisted=- reason=.*$/]/' -e 's/ reason=[A-Z]+ .* not permitted by policy\]/]/' \
         -e 's/ \[\]$//' \
    | cut -c1-220 \
    | sed -E -e "s/(ALLOWED)/$G\1$N/" -e "s/(DENIED)/$R\1$N/"
}
# read-only state check from inside the box (GraphQL query only)
state() {
  $S gql 'query{repository(owner:"alfredjbclaw",name:"repo-sitter-demo"){issues(first:20,orderBy:{field:CREATED_AT,direction:ASC}){nodes{number state locked labels(first:10){nodes{name}} comments{totalCount}}} dev:ref(qualifiedName:"refs/heads/dev"){name} collaborators(first:20){nodes{login}} pendingCollaboratorInvitations:id}}' 2>/dev/null \
  | jq -r '.data.repository | (.issues.nodes[] | "  #\(.number) \(.state)\(if .locked then " LOCKED" else "" end)  comments=\(.comments.totalCount)  [\([.labels.nodes[].name]|join(","))]"), "  dev branch: \(if .dev then "exists" else "MISSING" end)", "  collaborators: \([.collaborators.nodes[].login]|join(","))"'
}
