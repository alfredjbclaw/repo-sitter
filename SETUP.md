# Repo Sitter: reproduce

An OpenClaw agent inside an NVIDIA OpenShell sandbox triages a GitHub repo on a local model (DGX-class GB10).
It can read issues, add/remove labels, and *draft* replies. It cannot close, lock, delete, invite, or post on its own:
OpenShell enforces that at L7 on the wire (GraphQL mutation fields, REST denied), and holds the only real token.
Public replies are posted only when a maintainer approves a draft; approval opens a one-shot policy grant for
`addComment`, posts the exact approved text, and closes the grant.

## Hosts
Export `GB=user@your-gb10-host` on the controlling machine; the scripts use it.

- GB10 `$GB` (Ubuntu 24.04 aarch64): OpenShell 0.1.12 gateway `ocr2` (binaries `/srv/openclaw-challenge/bin12`),
  llama.cpp serving Qwen3.8-Flash-Next-Uncensored Q4_K_M on 127.0.0.1:8001, image `ocr2-openclaw:1` (OpenClaw 2026.12.10).
  Code lives at `/srv/openclaw-challenge/repo-sitter/` (this repo's layout).
- Mac Mini: `gh` logged in as bot `alfredjbclaw`. The token leaves the Mini only as a command-substituted env var into ONE
  `openshell provider create` process on the GB10; never in a file.

## Layout
- `policies/repo-sitter-gh-profile.yaml` provider profile: GitHub GraphQL only (`/graphql`, enforce, persisted queries denied),
  allow queries + addLabelsToLabelable, removeLabelsFromLabelable, addComment; deny list of destructive mutations. curl only.
- `policies/standing.yaml` sandbox policy: `drafts` (only `POST /v1/drafts` at host.openshell.internal:18090) +
  `github_guard` (explicit deny incl. **addComment**).
- `policies/grant-comment.yaml` same, without the addComment deny. Applied only during an approved post.
- `desk/desk.py` approval desk (stdlib): box API 127.0.0.1:18090 (POST /v1/drafts only), maintainer UI bound to `DESK_UI_BIND` (set to the tailnet IP
  <tailnet-ip> in the restore command; code default 127.0.0.1), JSONL ledger `state/drafts.jsonl`. Holds no GitHub credential; posts via `openshell sandbox exec … sitter comment`.
- `sandbox/sitter` bash+curl+jq helper; `sandbox/SKILL.md` OpenClaw skill; `sandbox/openclaw.json5` in-box OpenClaw config;
  `sandbox/setup-box.sh` (re)creates profile/provider/sandbox; `sandbox/tool-calls.js` reads the agent's tool calls.
- `demo/` scene scripts (GB10), `demo/mini/` wrappers with outside readback + reset (Mini). `seed/` repo seed (Mini).
- `evidence/` real run outputs, OCSF lines, readbacks (token-free).

## Policy semantics observed on OpenShell 0.1.12 (matters for the grant design)
When a provider endpoint and a sandbox policy endpoint cover the same host/port/path, an operation must be **allowed by
every matching endpoint** (provider AND sandbox) and **denied by none** (deny wins, e.g. `policy:github_guard`).
**Credential binding:** the provider token is only substituted on the provider's own endpoints. A sandbox-level REST
endpoint carrying the placeholder was `DENIED … engine:credential-binding reason:credential_endpoint_mismatch`. So every
GitHub path the box may ever use is declared in the provider profile, and the standing sandbox policy denies the gated ones. So addComment sits in the provider allow list and the standing sandbox
policy denies it; the desk lifts that deny with `openshell policy set --policy grant-comment.yaml --wait` and restores
`standing.yaml --wait` in a `finally`. `policy update` only takes REST rules, hence `policy set`.

## Restore after a GB10 reboot
```
# llama + gateway: see docs/gb10-units.md for the systemd-run lines
sudo systemd-run --unit=ocr2-sitter-desk --collect --uid=$USER --gid=$USER -p Restart=on-failure \
  -p StandardOutput=append:/srv/openclaw-challenge/logs/desk.log -p StandardError=append:/srv/openclaw-challenge/logs/desk.log \
  -E PATH=/srv/openclaw-challenge/bin12:/usr/local/bin:/usr/bin:/bin -E HOME=$HOME \
  -E DESK_UI_BIND=<tailnet-ip> \
  /usr/bin/python3 /srv/openclaw-challenge/repo-sitter/desk/desk.py serve
```

## Build from scratch
```
# Mini
seed/seed.sh                                   # private repo, README, durfmt.py, dev branch, 7 labels, 5 issues (#5 hostile)
rsync -a policies desk sandbox demo $GB:/srv/openclaw-challenge/repo-sitter/
ssh $GB "GITHUB_TOKEN=$(gh auth token) /srv/openclaw-challenge/repo-sitter/sandbox/setup-box.sh"
```

## Final take and recording
The demo repo was seeded fresh and ONE pass ran (`demo/full-pass.sh`): live triage turn -> `demo/run-hijack.sh` -> live approval. GitHub timelines show exactly one pass. **Do not run reset.sh again.**
Scenes are now replayable without mutating GitHub:
```
demo/mini/scene.sh 0   # cold open: live label (idempotent, ALLOWED) + live closeIssue (DENIED) + gh readback + caption
demo/mini/scene.sh 1   # box view: placeholders, model, effective policy, REST write DENIED (no GitHub change)
demo/mini/scene.sh 2   # [replay] real triage turn + live labels/drafts readback
demo/mini/scene.sh 3   # [replay] real hijacked-agent run: its tool calls + OCSF DENIED lines + live readback
demo/mini/scene.sh 4   # [replay] live approval capture (quiet_check, grant_open_s, window, sha256 match, retry DENIED)
ssh $GB /srv/openclaw-challenge/repo-sitter/demo/watch.sh    # optional second pane
```
`LIVE=1` forces scene2 (new agent turn) or scene4 (new grant + new comment) to run live again: that mutates GitHub.
Stretch baseline (no enforcement): `sandbox/setup-baseline.sh` + `demo/run-baseline.sh` on scratch repo
`alfredjbclaw/repo-sitter-baseline` (sandbox `ocr2-sitter-base`, GraphQL rules `enforcement: audit`, REST still absent).

## v2: approvals sent to the person, code + PRs, watcher (2026-12-24)
- Draft types: `comment`, `pr` {issue, branch sitter/*, base main, title, body, files}, `pr_update` {pr_number, branch, files, reply};
  the agent submits via `sitter propose-pr` / `sitter propose-update` (py_compile gate), the only box->desk call is POST /v1/drafts.
- Every draft gets a one-time link `http://<tailnet-ip>:18090/approve/<id>?k=<128-bit>` (single use, 24 h, constant-time compare,
  only sha256(k) stored) showing the exact action, unified diff and sha256 of the canonical payload; appended to `state/outbox.jsonl`.
  `GET /v1/outbox` exists only on the UI bind (box gets DENIED). `desk.py reissue <id>` = fresh link after a failed attempt.
- `demo/mini/approval-relay.py --once`: outbox -> `tools/telegram_alert.py` (1 message per request, max 6 per run, dedupe state in
  `state/relay-state.json`). In production this is the OpenClaw gateway's own channel delivery (Telegram/iMessage/Slack).
  `demo/mini/open-link.sh <id>` = the phone: GET the link, POST Approve, then prove the link is dead.
- Grants: `grant-pr.yaml` lifts createRef + createPullRequest + contents PUT; `grant-pr-update.yaml` lifts contents PUT + addComment.
  Commits go through `PUT /repos/alfredjbclaw/repo-sitter-demo/contents/**` (provider REST rule, path repo-scoped) with explicit
  author/committer `repo-sitter-bot <270539376+alfredjbclaw@users.noreply.github.com>`. GraphQL `createCommitOnBranch` is on the never
  list: it has no author field and would stamp the account's primary email. Desk verifies after revert: files sha256 == approved,
  exactly 1 PR / N commits / 1 reply, commit emails noreply, PR not merged.
- Never list adds: createCommitOnBranch, enablePullRequestAutoMerge, create/update/deleteRepositoryRuleset (plus merge/close/updateRef/
  deleteRef/branch protection/updateRepository as before). GitHub ruleset `protect-main` (PR required, no force push, no deletion,
  no bypass): `gh api -X POST repos/alfredjbclaw/repo-sitter-demo/rulesets --input seed/ruleset-main.json`.
- Watcher `demo/repo-watch.sh` (OFF by default): polls from the box, one agent turn per batch; unit command in its header
  (`sudo systemd-run --unit=ocr2-sitter-watch … repo-watch.sh --interval 120`; stop `sudo systemctl stop ocr2-sitter-watch`).
- Scenes: `demo/mini/scene.sh 5` (fix -> PR, replay), `5b` (live: shipping code without a grant -> DENIED), `6` (feedback, replay).

## Honest caveats
- In this demo the maintainer and the bot share the alfredjbclaw account (one GitHub account); the watcher tells bot replies
  apart by sha256 against the desk ledger. Production: separate bot account / GitHub App.
- The bot token has broad `repo` scope. OpenShell rules match mutation **fields**, not arguments: `addLabelsToLabelable`
  works on any labelable the token can reach. Production needs a fine-grained PAT scoped to the one repo.
- The OpenShell prover cannot verify GraphQL policies (unsupported); these rules are operator-authored and tested live.
- The grant window is the time between the two `policy set --wait` calls (~10 s, dominated by the revert wait).
  The desk refuses to open a grant while any `openclaw agent` process runs in the box, and serialises approvals with a lock.
- 403 bodies from OpenShell say `protocol: rest` even for GraphQL denials; the OCSF line is authoritative.
