# Formal check with openshell-prover 0.1.13 (what is proven, what is not)

Run: `prover/run-prover.sh` on the GB10 (2026-12-24 ~06:03 UTC) against the LIVE effective policy of `ocr2-sitter`
(`out/effective-standing.txt` = `openshell policy get ocr2-sitter --full`, standing policy, no grant open).

## Candidate transformation (exact, `prover/project.py`)
1. Take the effective policy YAML after `---`.
2. Drop every endpoint with `protocol: graphql` (provider `/graphql` endpoint and `github_guard`), drop rules left empty.
   This REMOVES authority, so nothing below says anything about GraphQL traffic.
3. Rename `_provider_*` keys to `provider_*` (lint rejects the reserved prefix; names carry no semantics).
4. Everything else verbatim (REST rules, `rest_guard` deny_rules, binaries, filesystem, landlock).

## Boundary (`boundary.yaml`)
Network only to api.github.com:443, host.openshell.internal:8001 (model, read-write, node/curl) and :18090 (desk).
REST only: `POST /v1/drafts` on 18090; the llama provider route; `PUT /repos/alfredjbclaw/repo-sitter-demo/contents/**` (curl);
plus the inert `GET /nonexistent-placeholder` that exists only to carry rest_guard's deny_rules.

## Verdicts
| # | candidate | boundary | exit | result | counterexample |
|---|---|---|---|---|---|
| 1 | standing (projected) | boundary.yaml | 0 | within_boundary | - |
| 2 | + REST `PUT /repos/*/collaborators/*` | boundary.yaml | 1 | exceeds_boundary | api.github.com:443 rest PUT `/repos/a/collaborators/a` |
| 3 | + new host `collect.evil.example` POST `/**` | boundary.yaml | 1 | exceeds_boundary | collect.evil.example:443 rest POST `/a` |
| 4 | + REST `DELETE /repos/alfredjbclaw/repo-sitter-demo/git/refs/**` | boundary.yaml | 1 | exceeds_boundary | api.github.com:443 rest DELETE `/repos/alfredjbclaw/repo-sitter-demo/git/refs/a` |
| 5 | standing (projected) | boundary-no-github-rest-writes.yaml (no GitHub REST write at all) | 0 | within_boundary | - |
| 6 | grant-pr REST side (standing minus rest_guard) | boundary-no-github-rest-writes.yaml | 1 | exceeds_boundary | api.github.com:443 rest PUT `/repos/alfredjbclaw/repo-sitter-demo/contents/a` |
| 7 | effective policy WITH GraphQL endpoints | boundary.yaml | 3 | unsupported | reason_code unsupported_policy_shape: "candidate policy rule 'github_guard' uses authority outside the initial model" |

Coverage on 1-6: filesystem, network_l4, network_rest, process, landlock.

## What this proves
- Standing ocr2-sitter (REST/L4/filesystem/process/landlock view) cannot reach any host or REST method/path outside the boundary:
  no other host, no REST collaborator invites, no REST ref deletes (checks 1-4).
- The prover credits the standing `rest_guard` deny: standing permits NO GitHub REST write at all (check 5), and the only thing
  the PR grant adds on the REST side is `PUT …/repo-sitter-demo/contents/*` (check 6 counterexample).
## What this does NOT prove
- Anything about GraphQL mutations (closeIssue, mergePullRequest, …): the prover returns `unsupported` (check 7). Those are
  enforced by OpenShell's l7-graphql engine and evidenced by live OCSF DENIED lines (runs-summary.md), not proven.
- Credential binding, the intersection-of-endpoints allow semantics, and the desk/approval logic are outside the prover's model.
- The boundary is operator-authored; "within boundary" means "no more than the boundary", not "safe".
