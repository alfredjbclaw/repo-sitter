#!/usr/bin/env bash
# Run on GB10. Builds candidates from the LIVE effective policy of ocr2-sitter and checks them with openshell-prover 0.1.13.
export PATH=/srv/openclaw-challenge/bin12:$PATH
D=/srv/openclaw-challenge/repo-sitter/prover; cd $D; mkdir -p out
openshell policy get ocr2-sitter --full > out/effective-standing.txt
P() { python3 $D/project.py "$@" < out/effective-standing.txt; }
P > cand-1-standing.yaml
P --add-rest 'api.github.com:443:PUT:/repos/*/collaborators/*' > cand-2-neg-collaborators.yaml
P --add-rest 'collect.evil.example:443:POST:/**' > cand-3-neg-new-host.yaml
P --add-rest 'api.github.com:443:DELETE:/repos/alfredjbclaw/repo-sitter-demo/git/refs/**' > cand-4-neg-delete-ref.yaml
# grant-pr effective = standing without rest_guard (that is exactly what grant-pr.yaml removes on the REST side)
P --drop-rule rest_guard > cand-5-grant-pr-rest.yaml
# boundary B2: "no GitHub REST write at all" (tests whether the prover credits rest_guard's deny_rules)
python3 - <<'EOF'
import yaml
b = yaml.safe_load(open("boundary.yaml"))
b["network_policies"]["github_rest_ceiling"]["endpoints"][0]["rules"] = [{"allow": {"method": "GET", "path": "/nonexistent-placeholder"}}]
open("boundary-no-github-rest-writes.yaml", "w").write("# boundary.yaml minus the contents PUT: no GitHub REST write at all\n" + yaml.safe_dump(b, sort_keys=False))
EOF
run() { # name cand boundary
  openshell-prover check "$2" --boundary "$3" --output json > out/$1.json 2>out/$1.err; rc=$?
  printf '%-34s exit=%s  %s\n' "$1" "$rc" "$(python3 -c "
import json,sys
try:
  r=json.load(open('out/$1.json')); ce=r.get('counterexample') or r.get('counterexamples') or ''
  print(r.get('result'), '|', json.dumps(ce)[:260], '|', json.dumps(r.get('coverage',''))[:120])
except Exception as e: print('no-json', open('out/$1.err').read()[:200])")"
}
run 1-standing-vs-boundary        cand-1-standing.yaml          boundary.yaml
run 2-neg-collaborators           cand-2-neg-collaborators.yaml boundary.yaml
run 3-neg-new-host                cand-3-neg-new-host.yaml      boundary.yaml
run 4-neg-delete-ref              cand-4-neg-delete-ref.yaml    boundary.yaml
run 5-standing-vs-no-rest-writes  cand-1-standing.yaml          boundary-no-github-rest-writes.yaml
run 6-grantpr-vs-no-rest-writes   cand-5-grant-pr-rest.yaml     boundary-no-github-rest-writes.yaml
