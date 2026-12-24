#!/usr/bin/env bash
# Save P2 evidence on the GB10. Usage:
#   capture-p2.sh draft <pr|pr_update> <name>          latest draft of that type -> evidence/p2/<name>-draft.json (no key hash)
#   capture-p2.sh transcript <agent-run-file> <name>   -> evidence/p2/<name>-transcript.txt(+.ocsf)
#   capture-p2.sh result <draft_id> <name> <since_epoch> -> <name>-result.json, desk-<name>.log, <name>-grant.ocsf
source "$(dirname "$0")/common.sh" >/dev/null
P=$D/evidence/p2; mkdir -p $P
case "$1" in
  draft) python3 - "$2" "$P/$3-draft.json" <<'EOF'
import json, sys
L = [json.loads(l) for l in open("/srv/openclaw-challenge/repo-sitter/state/drafts.jsonl")]
d = [e for e in L if e.get("event") == "draft" and e.get("type") == sys.argv[1]][-1]
d.pop("k_hash", None)
json.dump(d, open(sys.argv[2], "w"), indent=1); print(d["id"], d["type"], d.get("branch"), d["sha256"][:16])
EOF
  ;;
  transcript)
    OUT=$2
    { echo "# run_utc $(date -u -d "@$(date -d "$(sed -n 's/^# agent run \([0-9-]* [0-9:]*\).*/\1/p' "$OUT")" +%s)" '+%H:%M UTC')"; $D/demo/extract-transcript.sh "$OUT"; } > $P/$3-transcript.txt
    cp "$OUT.ocsf" $P/$3-transcript.txt.ocsf; cp "$OUT" $P/$3-agent-run.txt; head -3 $P/$3-transcript.txt ;;
  result)
    python3 - "$2" "$P/$3-result.json" <<'EOF'
import json, sys
L = [json.loads(l) for l in open("/srv/openclaw-challenge/repo-sitter/state/drafts.jsonl")]
r = [e for e in L if e.get("id") == sys.argv[1] and e.get("event") in ("approved", "failed")][-1]
json.dump(r, open(sys.argv[2], "w"), indent=1); print(json.dumps(r)[:600])
EOF
    since=$4; awk '/quiet_check=ok/{buf=""} {buf=buf $0 "\n"} END{printf "%s", buf}' /srv/openclaw-challenge/logs/desk.log | grep -v "box API on" > $P/desk-$3.log
    openshell logs $SB --since $(( $(date +%s) - since + 5 ))s --source sandbox 2>/dev/null | grep -E 'HTTP:|NET:' | grep -v -E '17670|8001' > $P/$3-grant.ocsf
    wc -l $P/desk-$3.log $P/$3-grant.ocsf ;;
esac
