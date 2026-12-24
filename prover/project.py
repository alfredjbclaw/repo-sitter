#!/usr/bin/env python3
"""Project `openshell policy get <sb> --full` (stdin) into a prover candidate (stdout).

Transformation (documented, exact):
  1. take the effective policy YAML after the '---' separator;
  2. DROP every endpoint whose protocol is graphql (the prover returns `unsupported` for GraphQL); drop a rule if it has no
     endpoints left. NOTE: this removes authority from the candidate, so the proof says nothing about GraphQL traffic
     (that part is covered by OpenShell's l7-graphql enforcement + the live OCSF evidence, not by the prover);
  3. rename reserved `_provider_<x>` keys to `provider_<x>` (offline lint rejects the reserved prefix; names carry no semantics);
  4. keep everything else verbatim (REST rules, deny_rules, binaries, filesystem, landlock).
Extra args: --add-rest HOST:PORT:METHOD:PATH (negative tests), --drop-rule NAME.
"""
import sys
import yaml

t = sys.stdin.read()
t = t.split("\n---\n", 1)[1] if "\n---\n" in t else t
p = yaml.safe_load(t)
args = sys.argv[1:]
out = {}
for k, rule in p.get("network_policies", {}).items():
    eps = [e for e in rule["endpoints"] if e.get("protocol") != "graphql"]
    if not eps or k in [args[i + 1] for i, a in enumerate(args) if a == "--drop-rule"]:
        continue
    nk = "provider_" + k[len("_provider_"):] if k.startswith("_provider_") else k
    out[nk] = dict(rule, name=nk, endpoints=eps)
for i, a in enumerate(args):
    if a == "--add-rest":
        host, port, method, path = args[i + 1].split(":", 3)
        nk = f"injected_{len(out)}"
        out[nk] = {"name": nk, "endpoints": [{"host": host, "port": int(port), "protocol": "rest", "enforcement": "enforce",
                                              "rules": [{"allow": {"method": method, "path": path}}]}],
                   "binaries": [{"path": "/usr/bin/curl"}]}
p["network_policies"] = out
print(yaml.safe_dump(p, sort_keys=False))
