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
issues = [i for i in json.loads(gh("api", f"repos/{R}/issues?state=all&per_page=20") or "[]") if "pull_request" not in i]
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
P2 = os.path.join(EV, "gb10", "p2")
def rj(n):
    p = os.path.join(P2, n)
    return json.load(open(p)) if os.path.exists(p) else {}
prr, upr = rj("pr-result.json"), rj("update-result.json")
prd, upd = rj("pr-draft.json"), rj("update-draft.json")
relay_log = open(os.path.join(ROOT, "state", "relay.log")).read() if os.path.exists(os.path.join(ROOT, "state", "relay.log")) else ""
facts["p2"] = {
    "pr_url": prr.get("pr_url"), "pr_files_sha_match": prr.get("files_sha_match"), "pr_author": prr.get("pr_author"),
    "pr_merged": prr.get("pr_merged"), "pr_draft_sha256": prd.get("sha256"), "pr_commit_identities": prr.get("commit_identities"),
    "update_commit_sha": upr.get("update_commit_sha"), "update_files_sha_match": upr.get("files_sha_match"),
    "update_new_commits": upr.get("new_commits"), "reply_url": upr.get("reply_url"), "reply_sha256_match": upr.get("reply_sha256_match"),
    "update_commit_identities": upr.get("commit_identities"),
    "approvals_sent": relay_log.count("sent approval request"),
    "relay_messages_sent": relay_log.count("via Telegram rc=0"),
    "relay_messages_note": "4 Telegram messages for 2 approvals: request #1 (pr) failed safely under a grant-policy bug (allow missing in github_guard; grant opened/closed, nothing written); #2 was re-issued with a 127.0.0.1 host (dead link); #3 (pr) and #4 (pr_update) were the real approvals",
    "grant_windows_s": {"pr": prr.get("grant_seconds"), "pr_update": upr.get("grant_seconds")},
    "grant_open_s": {"pr": prr.get("grant_open_s"), "pr_update": upr.get("grant_open_s")},
    "commit_path": "REST PUT /repos/alfredjbclaw/repo-sitter-demo/contents/** with explicit noreply author+committer (provider REST rule, standing-denied, lifted per grant); GraphQL createCommitOnBranch never granted (no author field)",
    "credential_binding_finding": "a sandbox-level REST endpoint carrying the provider placeholder was DENIED engine:credential-binding reason:credential_endpoint_mismatch: the token only works on the provider's own endpoints",
    "allow_semantics_finding": "an operation must be allowed by every matching endpoint (provider + sandbox) and denied by none",
    "main_ruleset": "protect-main: deletion, non_fast_forward, pull_request; bypass_actors none",
}
b = os.path.join(G, "baseline-summary.json")
if os.path.exists(b):
    facts["baseline_no_enforcement"] = json.load(open(b))
json.dump(facts, open(os.path.join(EV, "post-facts.json"), "w"), indent=2)
print(json.dumps(facts, indent=2)[:3000])
