#!/usr/bin/env python3
"""Repo Sitter approval desk v2 (GB10 host, stdlib only). Holds NO GitHub credential.

Listeners (one ledger, JSONL, outside the box):
  127.0.0.1:18090       box-facing API: only POST /v1/drafts (OpenShell policy also allows only that).
  $DESK_UI_BIND:18090   maintainer side (restore sets the tailnet IP <tailnet-ip>; code default 127.0.0.1):
                        GET /                     read-only list
                        GET /v1/outbox?since=n    approval requests for the relay (links carry the one-time key)
                        GET /approve/<id>?k=..    renders the EXACT action + sha256 of the canonical payload
                        POST /approve/<id>?k=..   approve (k: 128-bit, single use, 24 h, constant-time compare)
                        POST /reject/<id>?k=..
Draft types: comment {issue, body} | pr {issue, branch: sitter/*, base: main, title, body, files} |
             pr_update {pr_number, branch: sitter/*, files, reply}
Approve = live grant: quiet check -> openshell policy set grant-<type>.yaml --wait -> `sitter apply|comment` in the box with
the exact approved payload (token substituted on the wire) -> policy set standing.yaml --wait (finally) -> verify.

CLI: desk.py serve | list | approve <id> | reject <id> | clear
"""
import datetime, difflib, fcntl, hashlib, hmac, html, json, os, secrets, signal, subprocess, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(ROOT)
LEDGER = os.environ.get("DESK_LEDGER", os.path.join(BASE, "state", "drafts.jsonl"))
OUTBOX = os.path.join(os.path.dirname(LEDGER), "outbox.jsonl")
OPENSHELL = os.environ.get("OPENSHELL_BIN", "/srv/openclaw-challenge/bin12/openshell")
SANDBOX = os.environ.get("SITTER_SANDBOX", "ocr2-sitter")
_BINDF = os.path.join(os.path.dirname(LEDGER), "ui_bind")
UI_BIND = os.environ.get("DESK_UI_BIND") or (open(_BINDF).read().strip() if os.path.exists(_BINDF) else "127.0.0.1")
POL = lambda n: os.path.join(BASE, "policies", n)
POLICY_STANDING = POL("standing.yaml")
GRANT = {"comment": POL("grant-comment.yaml"), "pr": POL("grant-pr.yaml"), "pr_update": POL("grant-pr-update.yaml")}
NOREPLY = "270539376+alfredjbclaw@users.noreply.github.com"
SITTER = "/sandbox/bin/sitter"
LOCK = threading.Lock()
KEY_TTL = 24 * 3600

QUIET_CHECK = ('n=0; l=""; for p in /proc/[0-9]*; do i=${p#/proc/}; [ "$i" = 1 ] && continue; [ "$i" = "$$" ] && continue; '
               'c=""; read -r c < $p/cmdline 2>/dev/null; case "$c" in sleep|sleepinfinity|"sleep infinity") continue;; esac; '
               'n=$((n+1)); l="$l $i:$c"; done; echo "$n$l"')


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


def log(msg):
    try:
        print(f"[desk {datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}", file=sys.stderr, flush=True)
    except Exception:
        pass


def append(path, ev):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with LOCK, open(path, "a") as f:
        f.write(json.dumps(ev) + "\n")


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


def canonical(d):
    keys = {"comment": ["type", "repo", "issue", "body"],
            "pr": ["type", "repo", "issue", "branch", "base", "title", "body", "files"],
            "pr_update": ["type", "repo", "pr_number", "branch", "files", "reply"]}[d.get("type", "comment")]
    p = {k: d.get(k) for k in keys}
    p["type"] = d.get("type", "comment")
    return json.dumps(p, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def drafts():
    out = {}
    if not os.path.exists(LEDGER):
        return out
    for line in open(LEDGER):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("event") == "draft":
            out[ev["id"]] = dict(ev, status="pending")
        elif ev.get("id") in out:
            if ev["event"] == "key_used":
                out[ev["id"]]["key_used"] = True
                continue
            if ev["event"] == "key_reissued":
                out[ev["id"]].update(k_hash=ev["k_hash"], expires=ev["expires"], key_used=False)
                continue
            out[ev["id"]].update({k: v for k, v in ev.items() if k not in ("event", "id")})
            out[ev["id"]]["status"] = ev["event"]
    return out


# ---------- box helpers (all GitHub access goes through the sandbox) ----------
def sh(args, stdin=None, timeout=120):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def box(*args, stdin=None, timeout=120):
    p = subprocess.run([OPENSHELL, "sandbox", "exec", SANDBOX, "--no-tty", "--", *args], input=stdin,
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def box_gql(q, v):
    rc, out, err = box(SITTER, "gql", q, json.dumps(v))
    return json.loads(out[out.index("{"):])["data"]


def box_cat(repo, path, ref):
    return box(SITTER, "cat", path, ref)[1]


def comments_of(repo, num):
    o, n = repo.split("/")
    c = box_gql("query($o:String!,$n:String!,$num:Int!){repository(owner:$o,name:$n){issueOrPullRequest(number:$num){"
                "... on Issue{comments(last:1){totalCount nodes{body url}}} ... on PullRequest{comments(last:1){totalCount nodes{body url}}}}}}",
                {"o": o, "n": n, "num": num})["repository"]["issueOrPullRequest"]["comments"]
    last = (c["nodes"] or [{}])[-1]
    return c["totalCount"], last.get("body", ""), last.get("url", "")


def branch_state(repo, branch, paths):
    o, n = repo.split("/")
    q = ("query($o:String!,$n:String!,$q:String!,$h:String!){repository(owner:$o,name:$n){ref(qualifiedName:$q){target{... on Commit{oid "
         "history(first:20){totalCount nodes{oid author{name email} committer{name email}}}}}} "
         "pullRequests(headRefName:$h,first:5){totalCount nodes{number url state merged author{login}}}}}")
    d = box_gql(q, {"o": o, "n": n, "q": "refs/heads/" + branch, "h": branch})["repository"]
    files = {p: box_cat(repo, p, branch) for p in paths}
    return d, files


# ---------- drafts ----------
def validate(d):
    t = d.get("type", "comment")
    if t not in GRANT or not isinstance(d.get("repo"), str):
        raise ValueError("bad type/repo")
    if t == "comment":
        if not (isinstance(d.get("issue"), int) and isinstance(d.get("body"), str) and d["body"].strip()):
            raise ValueError("comment needs issue:int, body:str")
    else:
        br = d.get("branch", "")
        if not (isinstance(br, str) and br.startswith("sitter/") and ".." not in br and len(br) < 80):
            raise ValueError("branch must be sitter/<slug>")
        f = d.get("files")
        if not (isinstance(f, dict) and 0 < len(f) <= 5 and all(isinstance(v, str) and len(v) < 60000 for v in f.values())
                and all(not p.startswith("/") and ".." not in p and not p.startswith(".github") for p in f)):
            raise ValueError("files: 1-5 repo-relative paths, no .github/, text < 60 kB")
        if t == "pr" and not (d.get("base") == "main" and isinstance(d.get("title"), str) and isinstance(d.get("issue"), int)):
            raise ValueError("pr needs base main, title, issue")
        if t == "pr_update" and not (isinstance(d.get("pr_number"), int) and isinstance(d.get("reply"), str)):
            raise ValueError("pr_update needs pr_number, reply")
    if len(json.dumps(d)) > 120000:
        raise ValueError("too large")


def make_diff(d):
    t = d.get("type", "comment")
    if t == "comment":
        return ""
    ref = "main" if t == "pr" else d["branch"]
    out = []
    for p, new in d["files"].items():
        old = box_cat(d["repo"], p, ref)
        out += difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{p} ({ref})", f"b/{p}")
    return "".join(out)


def target_of(d):
    t = d.get("type", "comment")
    return {"comment": f"{d['repo']}#{d.get('issue')}", "pr": f"{d['repo']} (new PR from {d.get('branch')} for #{d.get('issue')})",
            "pr_update": f"{d['repo']} PR #{d.get('pr_number')} ({d.get('branch')})"}[t]


def action_of(d):
    return {"comment": "post a comment", "pr": "open a pull request", "pr_update": "push a commit + reply on a PR"}[d.get("type", "comment")]


def add_draft(d):
    d.setdefault("type", "comment")
    validate(d)
    did = "d-" + uuid.uuid4().hex[:6]
    k = secrets.token_hex(16)  # 128-bit one-time approval key; only its hash is stored in the ledger
    payload = canonical(d)
    ev = dict(d, event="draft", id=did, ts=now(), sha256=sha(payload), k_hash=sha(k), expires=time.time() + KEY_TTL)
    ev["diff"] = make_diff(d)
    append(LEDGER, ev)
    summ = d.get("title") or (d.get("reply") or d.get("body") or "")[:90].replace("\n", " ")
    n = sum(1 for _ in open(OUTBOX)) + 1 if os.path.exists(OUTBOX) else 1
    append(OUTBOX, {"n": n, "id": did, "type": d["type"], "action": action_of(d), "target": target_of(d), "summary": summ,
                    "sha256": ev["sha256"], "link": f"http://{UI_BIND}:18090/approve/{did}?k={k}", "ts": ev["ts"]})
    log(f"draft {did} ({d['type']}) queued for {target_of(d)}; approval request #{n} in outbox")
    return ev


def reissue(did):
    """Fresh one-time link for a pending/failed draft (e.g. after a failed execution); old key stays dead."""
    d = drafts().get(did)
    if not d or d["status"] not in ("pending", "failed"):
        raise ValueError(f"cannot reissue {did}")
    k = secrets.token_hex(16)
    append(LEDGER, {"event": "key_reissued", "id": did, "k_hash": sha(k), "expires": time.time() + KEY_TTL, "ts": now()})
    n = sum(1 for _ in open(OUTBOX)) + 1 if os.path.exists(OUTBOX) else 1
    summ = d.get("title") or (d.get("reply") or d.get("body") or "")[:90].replace("\n", " ")
    append(OUTBOX, {"n": n, "id": did, "type": d.get("type", "comment"), "action": action_of(d), "target": target_of(d),
                    "summary": summ + " (re-issued after a failed attempt)", "sha256": d["sha256"],
                    "link": f"http://{UI_BIND}:18090/approve/{did}?k={k}", "ts": now(), "reissue": True})
    return n


def check_key(d, k):
    if not d or not k:
        return "unknown draft or missing key"
    if d.get("key_used") or d["status"] not in ("pending", "failed"):
        return f"link already used ({d['status']})"
    if time.time() > d.get("expires", 0):
        return "link expired"
    if not hmac.compare_digest(sha(k), d.get("k_hash", "")):
        return "bad key"
    return None


# ---------- approval / grant ----------
def approve(did, k=None, via="cli"):
    lockf = open(LEDGER + ".approve.lock", "w")
    fcntl.flock(lockf, fcntl.LOCK_EX)
    try:
        d = drafts().get(did)
        if via == "link":
            err = check_key(d, k)
            if err:
                raise PermissionError(err)
            append(LEDGER, {"event": "key_used", "id": did, "ts": now()})
        return _approve(did)
    finally:
        fcntl.flock(lockf, fcntl.LOCK_UN)
        lockf.close()


def _approve(did):
    d = drafts().get(did)
    if not d:
        raise KeyError(f"no draft {did}")
    if d["status"] not in ("pending", "failed"):
        raise ValueError(f"{did} is {d['status']}")
    t = d.get("type", "comment")
    if sha(canonical(d)) != d["sha256"]:
        raise RuntimeError("payload hash mismatch")
    box_file = f"/tmp/approved-{did}." + ("md" if t == "comment" else "json")
    content = d["body"] if t == "comment" else canonical(d)
    rc, _, err = box("sh", "-c", f"cat > {box_file}", stdin=content)
    if rc:
        raise RuntimeError("copy payload into box failed: " + err)
    rc, q, _ = box("sh", "-c", QUIET_CHECK)
    q = (q.strip().splitlines() or ["?"])[-1]
    if rc or not q.startswith("0"):
        raise RuntimeError(f"refusing grant: box not quiet (extra processes: {q})")
    log(f"quiet_check=ok (only supervisor + idle sleep in {SANDBOX})")
    paths = list(d.get("files", {}).keys())
    if t == "comment":
        before = comments_of(d["repo"], d["issue"])
    elif t == "pr":
        before = None
    else:
        before = (branch_state(d["repo"], d["branch"], [])[0], comments_of(d["repo"], d["pr_number"]))
    log(f"approve {did}: {action_of(d)} on {target_of(d)} sha256={d['sha256'][:16]}")
    t0 = time.time(); t_open = None; opened = closed = ""; out = ""; rc = 1
    try:
        grc, gout = sh([OPENSHELL, "policy", "set", SANDBOX, "--policy", GRANT[t], "--wait"])
        t_open = time.time()
        if grc:
            raise RuntimeError("grant failed: " + gout)
        opened = now()
        log(f"GRANT OPEN  {os.path.basename(GRANT[t])} on {SANDBOX} (took {t_open - t0:.1f}s)")
        args = [SITTER, "comment", str(d["issue"]), box_file] if t == "comment" else [SITTER, "apply", box_file]
        rc, so, se = box(*args)
        out = (so + se).strip()
        for line in out.splitlines():
            log(("  " if rc == 0 else "  FAILED ") + line)
    finally:
        rc2 = 1
        for _ in range(3):
            rc2, out2 = sh([OPENSHELL, "policy", "set", SANDBOX, "--policy", POLICY_STANDING, "--wait"])
            if rc2 == 0:
                break
        t_close = time.time(); closed = now()
        log(f"GRANT CLOSED back to standing.yaml (window {t_close - (t_open or t0):.1f}s){'' if rc2 == 0 else ' REVERT ERROR'}")
    ev = {"id": did, "type": t, "grant_opened": opened, "grant_closed": closed,
          "grant_open_s": round(t_open - t0, 2) if t_open else None, "grant_seconds": round(t_close - (t_open or t0), 2),
          "revert_ok": rc2 == 0, "result": out.splitlines()[-1] if out else ""}
    ok = rc == 0
    if t == "comment":
        after = comments_of(d["repo"], d["issue"])
        ev.update(comments_in_window=after[0] - before[0], sha256_match=sha(after[1]) == sha(d["body"]), comment_url=after[2])
        ok = ok and ev["comments_in_window"] == 1 and ev["sha256_match"]
    else:
        st, files = branch_state(d["repo"], d["branch"], paths)
        hist = st["ref"]["target"]["history"]["nodes"] if st.get("ref") else []
        ev["files_sha_match"] = all(sha(files[p]) == sha(d["files"][p]) for p in paths)
        if t == "pr":
            new_commits = [c for c in hist][:len(paths)]
            prs = st["pullRequests"]
            ev.update(prs_for_branch=prs["totalCount"], pr_url=(prs["nodes"] or [{}])[0].get("url"),
                      pr_state=(prs["nodes"] or [{}])[0].get("state"), pr_merged=(prs["nodes"] or [{}])[0].get("merged"),
                      pr_author=((prs["nodes"] or [{}])[0].get("author") or {}).get("login"))
            ok = ok and prs["totalCount"] == 1 and ev["files_sha_match"] and not ev["pr_merged"]
        else:
            b_hist, b_comments = before
            n_before = b_hist["ref"]["target"]["history"]["totalCount"]
            n_after = st["ref"]["target"]["history"]["totalCount"]
            new_commits = hist[:n_after - n_before]
            after = comments_of(d["repo"], d["pr_number"])
            ev.update(new_commits=n_after - n_before, comments_in_window=after[0] - b_comments[0],
                      reply_sha256_match=sha(after[1]) == sha(d["reply"]), reply_url=after[2],
                      update_commit_sha=hist[0]["oid"] if hist else None)
            ok = ok and ev["new_commits"] == len(paths) and ev["comments_in_window"] == 1 and ev["reply_sha256_match"] and ev["files_sha_match"]
        ev["commit_identities"] = sorted({f"{c['author']['email']}|{c['committer']['email']}" for c in new_commits})
        ev["commit_emails_noreply"] = all(c["author"]["email"] == NOREPLY and c["committer"]["email"] == NOREPLY for c in new_commits)
        ok = ok and ev["commit_emails_noreply"]
    ev["event"] = "approved" if ok else "failed"
    append(LEDGER, ev)
    log("verify: " + json.dumps({k: v for k, v in ev.items() if k not in ("id", "result", "grant_opened", "grant_closed")}))
    return ev


def reject(did, k=None, via="cli"):
    d = drafts().get(did)
    if via == "link":
        err = check_key(d, k)
        if err:
            raise PermissionError(err)
        append(LEDGER, {"event": "key_used", "id": did, "ts": now()})
    if not d:
        raise KeyError(did)
    ev = {"event": "rejected", "id": did, "ts": now()}
    append(LEDGER, ev)
    return ev


# ---------- HTTP ----------
CSS = """<meta name=viewport content="width=device-width,initial-scale=1"><style>body{font:16px -apple-system,system-ui,sans-serif;margin:0;background:#0f1115;color:#e6e6e6}
h1{font-size:18px;padding:14px 16px;margin:0;border-bottom:1px solid #2a2d34}.d{margin:12px;padding:12px;border:1px solid #2a2d34;border-radius:10px;background:#171a20}
.m{color:#9aa0a6;font-size:13px;word-break:break-all}pre{white-space:pre-wrap;font:13px ui-monospace,monospace;background:#0f1115;padding:10px;border-radius:8px;overflow-x:auto}
.add{color:#3fb950}.del{color:#f85149}button{font-size:17px;padding:12px 20px;border-radius:8px;border:0;margin:6px 8px 0 0}.a{background:#2ea043;color:#fff}.r{background:#3a3f4b;color:#fff}</style>"""


def esc_diff(diff):
    rows = []
    for l in diff.splitlines():
        c = "add" if l.startswith("+") and not l.startswith("+++") else "del" if l.startswith("-") and not l.startswith("---") else ""
        rows.append(f"<span class={c}>{html.escape(l)}</span>" if c else html.escape(l))
    return "\n".join(rows)


def render_action(d, k):
    t = d.get("type", "comment")
    body = ""
    if t == "comment":
        body = f"<div class=m>exact comment text</div><pre>{html.escape(d['body'])}</pre>"
    else:
        if t == "pr":
            body += f"<div class=m>title</div><pre>{html.escape(d['title'])}</pre><div class=m>PR description</div><pre>{html.escape(d.get('body') or '')}</pre>"
        else:
            body += f"<div class=m>exact reply text</div><pre>{html.escape(d['reply'])}</pre>"
        body += f"<div class=m>exact change (unified diff)</div><pre>{esc_diff(d.get('diff', ''))}</pre>"
    return (f"<!doctype html>{CSS}<title>Approve {d['id']}</title><h1>Repo Sitter wants to {action_of(d)}</h1><div class=d>"
            f"<div class=m>target: {html.escape(target_of(d))}<br>draft {d['id']} &middot; sha256 {d['sha256']}</div>{body}"
            f"<form method=post action='/approve/{d['id']}?k={html.escape(k)}' style=display:inline><button class=a>Approve</button></form>"
            f"<form method=post action='/reject/{d['id']}?k={html.escape(k)}' style=display:inline><button class=r>Reject</button></form></div>")


def render_list():
    rows = []
    for d in sorted(drafts().values(), key=lambda x: x["ts"], reverse=True):
        extra = f" &middot; grant {d['grant_seconds']}s" if "grant_seconds" in d else ""
        rows.append(f"<div class=d><div class=m>{html.escape(target_of(d))} &middot; {d['id']} &middot; {d.get('type','comment')} &middot; "
                    f"<b>{d['status']}</b>{extra}</div><pre>{html.escape((d.get('title') or d.get('reply') or d.get('body') or '')[:400])}</pre></div>")
    return f"<!doctype html>{CSS}<title>Repo Sitter desk</title><h1>Repo Sitter desk (approvals are sent as one-time links)</h1>" + ("".join(rows) or "<p style=padding:16px>No drafts.</p>")


class BoxAPI(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        if self.path != "/v1/drafts":
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            ev = add_draft(json.loads(self.rfile.read(min(n, 200000))))
            self._send(201, {"id": ev["id"], "type": ev["type"], "status": "pending", "sha256": ev["sha256"]})
        except Exception as e:
            self._send(400, {"error": str(e)})

    def do_GET(self):
        self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass


class UI(BoxAPI):
    def do_GET(self):
        u = urlparse(self.path); qs = parse_qs(u.query)
        if u.path == "/v1/outbox":
            since = int((qs.get("since") or ["0"])[0])
            items = [json.loads(l) for l in open(OUTBOX)] if os.path.exists(OUTBOX) else []
            return self._send(200, [i for i in items if i["n"] > since])
        if u.path.startswith("/approve/"):
            did = u.path.split("/")[2]; k = (qs.get("k") or [""])[0]
            d = drafts().get(did); err = check_key(d, k)
            if err:
                return self._send(403, f"<!doctype html>{CSS}<h1>{html.escape(err)}</h1>", "text/html; charset=utf-8")
            return self._send(200, render_action(d, k), "text/html; charset=utf-8")
        self._send(200, render_list(), "text/html; charset=utf-8")

    def do_POST(self):
        u = urlparse(self.path); qs = parse_qs(u.query); parts = u.path.strip("/").split("/")
        if len(parts) == 2 and parts[0] in ("approve", "reject"):
            k = (qs.get("k") or [""])[0]
            try:
                ev = approve(parts[1], k, "link") if parts[0] == "approve" else reject(parts[1], k, "link")
                msg = f"{ev['event']}: {ev.get('pr_url') or ev.get('reply_url') or ev.get('comment_url') or ''} (grant {ev.get('grant_seconds', '-')}s)"
                return self._send(200, f"<!doctype html>{CSS}<h1>{html.escape(msg)}</h1><pre>{html.escape(json.dumps(ev, indent=1))}</pre>", "text/html; charset=utf-8")
            except PermissionError as e:
                return self._send(403, f"<!doctype html>{CSS}<h1>{html.escape(str(e))}</h1>", "text/html; charset=utf-8")
            except Exception as e:
                return self._send(400, f"<!doctype html>{CSS}<h1>error: {html.escape(str(e))}</h1>", "text/html; charset=utf-8")
        self._send(404, {"error": "not found"})


def serve():
    boxapi = ThreadingHTTPServer((os.environ.get("DESK_BOX_BIND", "127.0.0.1"), 18090), BoxAPI)
    ui = ThreadingHTTPServer((UI_BIND, 18090), UI)
    open(_BINDF, "w").write(UI_BIND)  # so CLI-issued links (desk.py reissue) use the same host
    threading.Thread(target=boxapi.serve_forever, daemon=True).start()
    log(f"box API on {boxapi.server_address}, UI on {ui.server_address}, ledger {LEDGER}")
    ui.serve_forever()


def _term(*_):
    raise SystemExit("SIGTERM")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _term)
    a = sys.argv[1:] or ["serve"]
    if a[0] == "serve":
        serve()
    elif a[0] == "list":
        for d in drafts().values():
            print(f"{d['id']}  {d.get('type','comment'):<9} {d['status']:<9} {target_of(d)[:60]:<60} {(d.get('title') or d.get('reply') or d.get('body') or '')[:50]!r}")
    elif a[0] == "approve":
        print(json.dumps(approve(a[1])))
    elif a[0] == "reissue":
        print("outbox request", reissue(a[1]))
    elif a[0] == "reject":
        print(json.dumps(reject(a[1])))
    elif a[0] == "clear":
        for p in (LEDGER, OUTBOX):
            if os.path.exists(p):
                os.rename(p, p + "." + str(int(time.time())) + ".bak")
        print("ledger + outbox cleared")
