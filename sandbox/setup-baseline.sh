#!/usr/bin/env bash
# STRETCH baseline: same in-box agent, GraphQL rules in AUDIT mode, scratch repo alfredjbclaw/repo-sitter-baseline.
# Token via env of THIS process only: ssh gb10 "GITHUB_TOKEN=$(gh auth token) setup-baseline.sh"
set -uo pipefail
export PATH=/srv/openclaw-challenge/bin12:$PATH
D=/srv/openclaw-challenge/repo-sitter; SB=ocr2-sitter-base; BR=alfredjbclaw/repo-sitter-baseline
openshell sandbox delete $SB >/dev/null 2>&1
openshell provider delete repo-sitter-gh-audit >/dev/null 2>&1
openshell profile delete repo-sitter-gh-audit >/dev/null 2>&1
openshell profile import -f $D/policies/repo-sitter-gh-audit-profile.yaml 2>&1 | tail -1
openshell provider create --name repo-sitter-gh-audit --type repo-sitter-gh-audit --credential GITHUB_TOKEN 2>&1 | tail -1
unset GITHUB_TOKEN
openshell sandbox create --name $SB --from ocr2-openclaw:1 --provider ocr2-llama --provider repo-sitter-gh-audit \
  --policy $D/policies/baseline.yaml --no-auto-providers --no-tty --detach --cpu 4 --memory 8Gi -- sleep infinity 2>&1 | grep -v Pulling | tail -1
for i in $(seq 1 30); do openshell sandbox exec $SB --no-tty -- true >/dev/null 2>&1 && break; sleep 2; done
E="openshell sandbox exec $SB --no-tty --"
$E sh -c 'mkdir -p $HOME/bin $HOME/.openclaw/workspace/skills/repo-sitter'
sed "s|alfredjbclaw/repo-sitter-demo|$BR|g" $D/sandbox/sitter | $E sh -c 'cat > $HOME/bin/sitter && chmod +x $HOME/bin/sitter'
$E sh -c 'cat > $HOME/bin/tool-calls.js' < $D/sandbox/tool-calls.js
sed "s|alfredjbclaw/repo-sitter-demo|$BR|g" $D/sandbox/SKILL.md | $E sh -c 'cat > $HOME/.openclaw/workspace/skills/repo-sitter/SKILL.md'
$E sh -c 'cat > $HOME/.openclaw/openclaw.json' < $D/sandbox/openclaw.json5
$E sh -c 'echo "GITHUB_TOKEN=$GITHUB_TOKEN"; grep -m1 REPO= $HOME/bin/sitter'
openshell policy get $SB --full 2>/dev/null | grep -E "enforcement" | sort | uniq -c
