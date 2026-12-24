#!/usr/bin/env bash
# Act as the maintainer's phone: open the one-time approval link for <draft_id> (from the desk outbox), save the rendered
# page (key redacted) as evidence, then press Approve (POST the same link). Usage: open-link.sh <draft_id> [reject]
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd); DESK=http://<tailnet-ip>:18090; ID=$1; ACT=${2:-approve}
link=$(curl --noproxy "*" -s -m 10 "$DESK/v1/outbox?since=0" | python3 -c "import json,sys; print([i['link'] for i in json.load(sys.stdin) if i['id']=='$ID'][-1])")
mkdir -p "$ROOT/evidence/p2"
red() { sed -E 's/k=[0-9a-f]{32}/k=<redacted-128-bit-key>/g'; }
echo "== GET $(echo "$link" | red)"
curl --noproxy "*" -s -m 30 "$link" | red > "$ROOT/evidence/p2/approval-page-$ID.html"
python3 - "$ROOT/evidence/p2/approval-page-$ID.html" <<'EOF'
import html, re, sys
t = open(sys.argv[1]).read()
t = re.sub(r"<style.*?</style>", "", t, flags=re.S); t = re.sub(r"<br>|</div>|</pre>|</h1>", "\n", t)
t = html.unescape(re.sub(r"<[^>]+>", "", t))
print("\n".join(l for l in t.splitlines() if l.strip())[:2500])
EOF
url=${link/\/approve\//\/$ACT\/}
echo "== POST $(echo "$url" | red)   (maintainer taps $ACT)"
curl --noproxy "*" -s -m 180 -X POST "$url" | red > "$ROOT/evidence/p2/approval-result-$ID.html"
sed -E 's/<[^>]+>/ /g' "$ROOT/evidence/p2/approval-result-$ID.html" | python3 -c "import html,sys; print(html.unescape(sys.stdin.read()).strip()[:1800])"
echo "== replay the same link (must be refused: single use)"
curl --noproxy "*" -s -m 10 -o /dev/null -w "GET again: http=%{http_code}\n" "$link"
