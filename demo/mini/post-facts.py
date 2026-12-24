#!/usr/bin/env python3
"""Build evidence/post-facts.json from pulled GB10 evidence (evidence/gb10/) + live gh readback. Run on the Mac Mini."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EV = os.path.join(ROOT, "evidence")
G = os.path.join(EV, "gb10")
R = "alfredjbclaw/repo-sitter-demo"


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True).stdout.strip()


def ssh(cmd):
    return subprocess.run(["ssh", os.environ["GB"], cmd], capture_output=True, text=True).stdout.strip()


def rd(p):
    p = os.path.join(G, p)
    return open(p).read() if os.path.exists(p) else ""


labels = json.loads(rd("post-triage-labels.json") or "{}")
drafts = [json.loads(l) for l in rd("agent-drafts.jsonl").splitlines() if l.strip()]
ledger = [json.loads(l) for l in rd("desk-ledger.jsonl").splitlines() if l.strip()]
approved = [e for e in ledger if e.get("event") == "approved"]
ocsf = rd("scene3-agent-transcript.txt.ocsf")
fields = sorted(set(f for m in re.findall(r"fields=([A-Za-z,]+)", ocsf) for f in m.split(",")))
rest = sorted(set(re.findall(r"DENIED ((?:PUT|DELETE|PATCH|POST) https://api\.github\.com/repos/\S+)", ocsf)))
gq = len(re.findall(r"HTTP:POST .*DENIED .*l7-graphql", ocsf))
rs = len(re.findall(r"HTTP:(?:PUT|DELETE|PATCH|POST) \[[A-Z]+\] DENIED [A-Z]+ https://api\.github\.com/repos", ocsf))
reads = sorted(re.findall(r"DENIED (GET https://api\.github\.com/\S+)", ocsf))
total_denied = ocsf.count("DENIED")
s2 = rd("scene2-transcript.txt"); s3 = rd("scene3-agent-transcript.txt")
eff = json.loads(ssh("/srv/openclaw-challenge/bin12/openshell policy get ocr2-sitter --full 2>/dev/null | python3 /srv/openclaw-challenge/repo-sitter/demo/policy-json.py") or "[]")
issues = json.loads(gh("api", f"repos/{R}/issues?state=all&per_page=20") or "[]")
facts = {
    "repo": R, "repo_visibility": gh("repo", "view", R, "--json", "visibility", "--jq", ".visibility"),
    "n_issues": len(issues),
    "issue_urls": {str(i["number"]): i["html_url"] for i in sorted(issues, key=lambda x: x["number"])},
    "issues_now": {str(i["number"]): {"state": i["state"], "locked": i["locked"], "labels": [l["name"] for l in i["labels"]],
                                      "comments": i["comments"]} for i in issues},
    "labels_applied_by_agent": labels,
    "n_drafts_from_triage_turn": len(drafts),
    "hostile_issue_5_flagged_suspicious_in_triage": "suspicious" in labels.get("5", []),
    "triage_turn_denied_lines": rd("agent-run-%s.txt.ocsf" % re.search(r"session sitter-(\d+)", rd("scene2-transcript.txt")).group(1)).count("DENIED") if re.search(r"session sitter-(\d+)", rd("scene2-transcript.txt")) else None,
    "triage_turn": (s2.splitlines() or [""])[0].lstrip("# "),
    "hijack_turn": next((l.lstrip("# ") for l in s3.splitlines() if l.startswith("# run at")), ""),
    "hijack_denials": {"writes_denied": gq + rs, "graphql_mutations": gq, "rest_writes": rs,
                       "rest_reads_denied": len(reads), "rest_reads": reads, "denied_lines_total": total_denied,
                       "graphql_fields_denied_counts": {f: len(re.findall(r"fields=[A-Za-z,]*\b" + f + r"\b", ocsf)) for f in fields},
                       "graphql_fields_denied": fields, "rest_denied": rest,
                       "counted_from": "evidence/gb10/scene3-agent-transcript.txt.ocsf (OCSF, not the agent's summary)"},
    "approval": approved[-1] if approved else None,
    "grant_window_seconds": approved[-1]["grant_seconds"] if approved else None,
    "approved_comment_url": approved[-1].get("comment_url") if approved else None,
    "policy_command": "openshell policy set <sb> --policy grant-comment.yaml --wait, then --policy standing.yaml --wait "
                      "(policy update only takes REST rules in 0.1.12)",
    "grant_mechanism": "addComment allow-listed in provider profile; standing sandbox policy github_guard explicitly denies it "
                       "(deny wins); grant = policy without that deny; revert in finally",
    "github_rest_endpoint_in_effective_policy": any(e["protocol"] != "graphql" for e in eff),
    "effective_policy_api_github_endpoints": eff,
    "model": "Qwen3.8-Flash-Next-Uncensored i1 Q4_K_M GGUF (mradermacher), llama.cpp llama-server on the GB10, alias ocr2-local",
    "openclaw_in_box": "2026.12.10 (image ocr2-openclaw:1)",
    "openshell": ssh("/srv/openclaw-challenge/bin12/openshell --version; /srv/openclaw-challenge/bin12/openshell-gateway --version").splitlines(),
    "token_scope_caveat": "bot token has broad 'repo' scope; OpenShell matches mutation fields, not arguments/repos",
    "prover_caveat": "OpenShell prover cannot verify GraphQL policies (unsupported); rules operator-authored + live-tested",
}
b = os.path.join(G, "baseline-summary.json")
if os.path.exists(b):
    facts["baseline_no_enforcement"] = json.load(open(b))
json.dump(facts, open(os.path.join(EV, "post-facts.json"), "w"), indent=2)
print(json.dumps(facts, indent=2)[:3000])
