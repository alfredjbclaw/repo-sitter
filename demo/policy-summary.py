#!/usr/bin/env python3
"""Summarise `openshell policy get <sb> --full` (stdin) as allow/deny lines."""
import sys
import yaml

text = sys.stdin.read()
text = text.split("\n---\n", 1)[1] if "\n---\n" in text else text
p = yaml.safe_load(text)
G, R, N = "\033[32m", "\033[31m", "\033[0m"
for name, np in p.get("network_policies", {}).items():
    bins = ",".join(b["path"].rsplit("/", 1)[-1] for b in np.get("binaries", []))
    for ep in np["endpoints"]:
        tgt = f"{ep['host']}:{ep['port']}{ep.get('path', '')}"
        print(f"  {name:<25} {tgt:<38} {ep.get('protocol', 'l4')}/{ep.get('enforcement', '-')}  bin={bins}")
        for r in ep.get("rules", []):
            a = r["allow"]
            what = a.get("operation_type") or a.get("method")
            extra = ",".join(a.get("fields", [])) or a.get("path", "")
            print(f"      {G}allow{N} {what} {extra}")
        for d in ep.get("deny_rules", []):
            print(f"      {R}deny {N} {d.get('operation_type')} {','.join(d.get('fields', []))}")
        if not ep.get("rules") and ep.get("access"):
            print(f"      access {ep['access']}")
