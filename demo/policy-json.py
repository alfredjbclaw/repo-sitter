#!/usr/bin/env python3
"""stdin: `openshell policy get <sb> --full` -> JSON list of endpoints for host argv[1] (default api.github.com)."""
import json, sys
import yaml

host = sys.argv[1] if len(sys.argv) > 1 else "api.github.com"
t = sys.stdin.read()
t = t.split("\n---\n", 1)[1] if "\n---\n" in t else t
p = yaml.safe_load(t)
print(json.dumps([dict(policy=k, host=e["host"], port=e["port"], path=e.get("path"), protocol=e.get("protocol"),
                       enforcement=e.get("enforcement"))
                  for k, v in p["network_policies"].items() for e in v["endpoints"] if e["host"] == host]))
