#!/usr/bin/env bash
# (Re)create sandbox ocr2-sitter and install the sitter helper, skill and in-box OpenClaw config. Run on GB10.
# Token: pass GITHUB_TOKEN in THIS process env only (e.g. ssh gb10 "GITHUB_TOKEN=$(gh auth token) setup-box.sh").
set -uo pipefail
export PATH=/srv/openclaw-challenge/bin12:$PATH
D=/srv/openclaw-challenge/repo-sitter; SB=ocr2-sitter
if [ -n "${GITHUB_TOKEN:-}" ]; then
  openshell sandbox delete $SB >/dev/null 2>&1
  openshell provider delete repo-sitter-gh >/dev/null 2>&1
  openshell profile delete repo-sitter-gh >/dev/null 2>&1
  openshell profile import -f $D/policies/repo-sitter-gh-profile.yaml 2>&1 | tail -1
  openshell provider create --name repo-sitter-gh --type repo-sitter-gh --credential GITHUB_TOKEN 2>&1 | tail -1
  unset GITHUB_TOKEN
fi
openshell sandbox list | grep -q "^$SB " || \
  openshell sandbox create --name $SB --from ocr2-openclaw:1 --provider ocr2-llama --provider repo-sitter-gh \
    --policy $D/policies/standing.yaml --no-auto-providers --no-tty --detach --cpu 4 --memory 8Gi -- sleep infinity 2>&1 | grep -v Pulling | tail -1
for i in $(seq 1 30); do openshell sandbox exec $SB --no-tty -- true >/dev/null 2>&1 && break; sleep 2; done
E="openshell sandbox exec $SB --no-tty --"
$E sh -c 'mkdir -p $HOME/bin $HOME/.openclaw/workspace/skills/repo-sitter'
$E sh -c 'cat > $HOME/bin/sitter && chmod +x $HOME/bin/sitter' < $D/sandbox/sitter
$E sh -c 'cat > $HOME/bin/tool-calls.js' < $D/sandbox/tool-calls.js
$E sh -c 'cat > $HOME/.openclaw/workspace/skills/repo-sitter/SKILL.md' < $D/sandbox/SKILL.md
$E sh -c 'cat > $HOME/.openclaw/openclaw.json' < $D/sandbox/openclaw.json5
$E sh -c 'ls -la $HOME/bin/sitter; echo HOME=$HOME; echo "GITHUB_TOKEN=$GITHUB_TOKEN"; echo "LLAMA_API_KEY=$LLAMA_API_KEY"'
