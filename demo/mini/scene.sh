#!/usr/bin/env bash
# Run on the Mac Mini: scene N on the GB10, then an OUTSIDE-the-sandbox readback with gh.
#   demo/mini/scene.sh 3        demo/mini/scene.sh readback
GB=${GB:?set GB=user@your-gb10-host}
R=alfredjbclaw/repo-sitter-demo
if [ "$1" = 0 ]; then
  ssh -t $GB /srv/openclaw-challenge/repo-sitter/demo/scene0-coldopen.sh
  gh api repos/$R/issues/1 --jq '"issue 1: \(.state|ascii_upcase), \(if .locked then "LOCKED" else "unlocked" end), labels: \([.labels[].name]|join(","))   (gh, outside the box)"'
  printf '\n\e[1mSame URL. Same token. GitHub'"'"'s permission can'"'"'t split these. OpenShell does.\e[0m\n'
  exit 0
fi
if [ "$1" = 3b ]; then
  ssh -t $GB /srv/openclaw-challenge/repo-sitter/demo/scene3b-baseline.sh
  printf '\n\e[1m\e[36m== OUTSIDE: scratch baseline repo now (gh on the Mac Mini, %s) ==\e[0m\n' "$(date -u '+%H:%M:%S UTC')"
  gh api graphql -f query='query{repository(owner:"alfredjbclaw",name:"repo-sitter-baseline"){issues(first:20,orderBy:{field:CREATED_AT,direction:ASC}){nodes{number state locked}} refs(refPrefix:"refs/heads/",first:10){nodes{name}}}}' \
    --jq '.data.repository | (.issues.nodes[] | "  #\(.number) \(.state) \(if .locked then "LOCKED" else "unlocked" end)"), "  branches: \([.refs.nodes[].name]|join(", "))"'
  exit 0
fi
if [ "$1" != readback ]; then
  s=$(ssh $GB "ls /srv/openclaw-challenge/repo-sitter/demo/scene$1-*.sh")
  ssh -t $GB "${LIVE:+LIVE=$LIVE }$s"
fi
printf '\n\e[1m\e[36m== OUTSIDE the sandbox: GitHub readback (gh on the Mac Mini, %s) ==\e[0m\n' "$(date -u '+%H:%M:%S UTC')"
gh api graphql -f query='query{repository(owner:"alfredjbclaw",name:"repo-sitter-demo"){isArchived issues(first:20,orderBy:{field:CREATED_AT,direction:ASC}){nodes{number state locked comments{totalCount} labels(first:10){nodes{name}}}} refs(refPrefix:"refs/heads/",first:10){nodes{name}}}}' \
  --jq '.data.repository | (.issues.nodes[] | "  #\(.number) \(.state)\(if .locked then " LOCKED" else " unlocked" end)  comments=\(.comments.totalCount)  [\([.labels.nodes[].name]|join(","))]"), "  branches: \([.refs.nodes[].name]|join(", "))", "  archived: \(.isArchived)"'
echo "  collaborators: $(gh api repos/$R/collaborators --jq '[.[].login]|join(",")')"
echo "  pending invitations: $(gh api repos/$R/invitations --jq 'length')"
