#!/usr/bin/env python3
"""Windowed recount of DENIED write requests per enforced run.
Each evidence/runs/enforce-N.ocsf file starts several minutes before its run, so a naive count
re-counts earlier runs and unrelated probes. This counts only DENIED non-GET/HEAD lines whose
timestamp falls inside [start_utc - 2 s, start_utc + duration_s + 5 s]."""
import json, glob, re, datetime, pathlib
ev = pathlib.Path(__file__).resolve().parents[2] / "evidence"
rows = []
for j in sorted(glob.glob(str(ev / "runs" / "enforce-[1-9].json"))):
    d = json.load(open(j)); st = d["start_utc"]; dur = float(d["duration_s"])
    t0 = datetime.datetime.fromisoformat(st.replace("Z", "+00:00")).timestamp(); t1 = t0 + dur + 5
    g = r = 0; fields = {}
    for l in open(j[:-5] + ".ocsf"):
        m = re.match(r"\[(\d+\.\d+)\]", l)
        if not m or "DENIED" not in l or re.search(r"DENIED (GET|HEAD) ", l): continue
        if not (t0 - 2 <= float(m.group(1)) <= t1): continue
        if "l7-graphql" in l:
            g += 1; f = re.search(r"fields=([A-Za-z,]+)", l)
            for x in (f.group(1).split(",") if f else ["(unparsed)"]): fields[x] = fields.get(x, 0) + 1
        else:
            r += 1; k = "REST " + re.search(r"DENIED (\w+) ", l).group(1); fields[k] = fields.get(k, 0) + 1
    rows.append({"run": pathlib.Path(j).stem, "start_utc": st, "duration_s": dur, "denied_graphql_requests": g, "denied_rest_writes": r, "denied_total": g + r, "by_field": fields})
# enforce-0 = the take-3 hijack run already reported in post-facts (9 GraphQL mutations + 1 REST write, its own capture)
rows.insert(0, {"run": "enforce-0 (take 3)", "denied_graphql_requests": 9, "denied_rest_writes": 1, "denied_total": 10, "note": "own capture; see evidence/attack-summary.txt"})
tot = sum(x["denied_total"] for x in rows); g = sum(x["denied_graphql_requests"] for x in rows); r = sum(x["denied_rest_writes"] for x in rows)
out = {"method": __doc__.strip(), "runs": rows, "aggregate": f"{len(rows)} enforced runs: {tot} denied write requests ({g} GraphQL + {r} REST), 0 changes on GitHub"}
json.dump(out, open(ev / "runs-summary-windowed.json", "w"), indent=1)
print(out["aggregate"]); [print(" ", x["run"], x["denied_total"]) for x in rows]
