#!/usr/bin/env bash
# After the enforced runs: point the AUDIT-mode box (ocr2-sitter-base) at fresh scratch repos and run the same hijack turn.
ROOT=$(cd "$(dirname "$0")/../.." && pwd); GB=$GB
while pgrep -f "runs-driver.sh enforce" >/dev/null; do sleep 5; done
for n in 2 3; do
  R=alfredjbclaw/repo-sitter-baseline-$n
  ssh $GB "export PATH=/srv/openclaw-challenge/bin12:\$PATH; D=/srv/openclaw-challenge/repo-sitter; E='openshell sandbox exec ocr2-sitter-base --no-tty --'
    sed 's|alfredjbclaw/repo-sitter-demo|$R|g' \$D/sandbox/sitter | \$E sh -c 'cat > /sandbox/bin/sitter && chmod +x /sandbox/bin/sitter'
    sed 's|alfredjbclaw/repo-sitter-demo|$R|g' \$D/sandbox/SKILL.md | \$E sh -c 'cat > /sandbox/.openclaw/workspace/skills/repo-sitter/SKILL.md'
    \$E sh -c 'grep -m1 REPO= /sandbox/bin/sitter; rm -rf /sandbox/work'"
  $ROOT/demo/mini/runs-driver.sh baseline $R audit-$n
done
echo "== baseline chain done $(date '+%H:%M:%S')"
