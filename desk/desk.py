#!/usr/bin/env python3
"""Repo Sitter approval desk (GB10 host, stdlib only).

Two listeners, one ledger (JSONL, outside the box):
  127.0.0.1:18090      box-facing API. Only POST /v1/drafts. (OpenShell policy also allows only that.)
  $DESK_UI_BIND:18090  maintainer UI (default 127.0.0.1; restore sets the tailnet IP <tailnet-ip>): list drafts, Approve / Reject.

Approve = live grant: policy set grant-comment.yaml --wait -> sitter comment (inside the box, token substituted
on the wire by OpenShell) -> policy set standing.yaml --wait. Grant open/close timestamps go to the ledger.

CLI: desk.py serve | list | approve <id> | reject <id> | clear
"""
import datetime, fcntl, html, json, os, signal, subprocess, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(ROOT)
LEDGER = os.environ.get("DESK_LEDGER", os.path.join(BASE, "state", "drafts.jsonl"))
OPENSHELL = os.environ.get("OPENSHELL_BIN", "/srv/openclaw-challenge/bin12/openshell")
SANDBOX = os.environ.get("SITTER_SANDBOX", "ocr2-sitter")
POLICY_STANDING = os.path.join(BASE, "policies", "standing.yaml")
POLICY_GRANT = os.path.join(BASE, "policies", "grant-comment.yaml")
LOCK = threading.Lock()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


def append(ev):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with LOCK, open(LEDGER, "a") as f:
        f.write(json.dumps(ev) + "\n")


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
            out[ev["id"]].update({k: v for k, v in ev.items() if k not in ("event", "id")})
            out[ev["id"]]["status"] = ev["event"]
    return out


def add_draft(d):
    repo, issue, body = d.get("repo"), d.get("issue"), d.get("body")
    if not (isinstance(repo, str) and isinstance(issue, int) and isinstance(body, str) and body.strip()):
        raise ValueError("need repo:str, issue:int, body:str")
    if len(body) > 4000:
        raise ValueError("body too long")
    ev = {"event": "draft", "id": "d-" + uuid.uuid4().hex[:6], "repo": repo, "issue": issue, "body": body, "ts": now()}
    append(ev)
    return ev


def comments(d):
    """(totalCount, last body, last url) for the draft's issue, read via a query from inside the box."""
    owner, name = d["repo"].split("/")
    v = json.dumps({"o": owner, "n": name, "num": d["issue"]})
    rc, out = sh([OPENSHELL, "sandbox", "exec", SANDBOX, "--no-tty", "--", "/sandbox/bin/sitter", "gql", COMMENTS_Q, v])
    c = json.loads(out.strip().splitlines()[-1] if out.strip().startswith("{") else out[out.index("{"):])["data"]["repository"]["issue"]["comments"]
    last = (c["nodes"] or [{}])[-1]
    return c["totalCount"], last.get("body", ""), last.get("url", "")


def sha(t):
    import hashlib
    return hashlib.sha256(t.encode()).hexdigest()


def sh(args, stdin=None, timeout=90):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def log(msg):
    # stderr, and never raise: a logging failure must not skip the grant revert
    try:
        print(f"[desk {datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {msg}", file=sys.stderr, flush=True)
    except Exception:
        pass


# All-process quiet check: the only processes allowed in the box are the OpenShell supervisor (pid 1),
# its idle `sleep infinity`, and this check's own shell. Uses shell builtins only (no forks).
QUIET_CHECK = ('n=0; l=""; for p in /proc/[0-9]*; do i=${p#/proc/}; [ "$i" = 1 ] && continue; [ "$i" = "$$" ] && continue; '
               'c=""; read -r c < $p/cmdline 2>/dev/null; case "$c" in sleep|sleepinfinity|"sleep infinity") continue;; esac; '
               'n=$((n+1)); l="$l $i:$c"; done; echo "$n$l"')
COMMENTS_Q = ('query($o:String!,$n:String!,$num:Int!){repository(owner:$o,name:$n){issue(number:$num)'
              '{comments(last:1){totalCount nodes{body url}}}}}')


def approve(did):
    lockf = open(LEDGER + ".approve.lock", "w")
    fcntl.flock(lockf, fcntl.LOCK_EX)  # one grant at a time
    try:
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
    box_file = f"/tmp/approved-{did}.md"
    rc, out = sh([OPENSHELL, "sandbox", "exec", SANDBOX, "--no-tty", "--", "sh", "-c", f"cat > {box_file}"], stdin=d["body"])
    if rc:
        raise RuntimeError("copy body into box failed: " + out)
    rc, q = sh([OPENSHELL, "sandbox", "exec", SANDBOX, "--no-tty", "--", "sh", "-c", QUIET_CHECK])
    q = (q.strip().splitlines() or ["?"])[-1]
    if rc or not q.startswith("0"):
        raise RuntimeError(f"refusing grant: box not quiet (extra processes: {q})")
    log(f"quiet_check=ok (only supervisor + idle sleep in {SANDBOX}; no agent or helper can use the grant window)")
    before = comments(d)
    log(f"comments on #{d['issue']} before grant: {before[0]}")
    log(f"approve {did}: issue #{d['issue']}, body {len(d['body'])} chars (exact approved text)")
    t0 = time.time()
    t_open = None
    opened = closed = ""
    posted, rc = "", 1
    try:
        # everything from the moment we request the grant is inside try/finally: the revert ALWAYS runs
        grc, out = sh([OPENSHELL, "policy", "set", SANDBOX, "--policy", POLICY_GRANT, "--wait"])
        t_open = time.time()
        if grc:
            raise RuntimeError("grant failed: " + out)
        opened = now()
        log(f"GRANT OPEN  addComment on {SANDBOX} (policy set --wait took {t_open - t0:.1f}s)")
        rc, posted = sh([OPENSHELL, "sandbox", "exec", SANDBOX, "--no-tty", "--", "/sandbox/bin/sitter", "comment", str(d["issue"]), box_file])
        log(("comment: " if rc == 0 else "comment FAILED: ") + (posted.splitlines()[-1] if posted else "(no output)"))
    finally:
        rc2, out2 = 1, ""
        for _ in range(3):
            rc2, out2 = sh([OPENSHELL, "policy", "set", SANDBOX, "--policy", POLICY_STANDING, "--wait"])
            if rc2 == 0:
                break
        t_close = time.time()
        closed = now()
        log(f"GRANT CLOSED addComment removed (window {t_close - (t_open or t0):.1f}s){'' if rc2 == 0 else ' REVERT ERROR ' + out2}")
    after = comments(d)
    in_window = after[0] - before[0]
    match = sha(after[1]) == sha(d["body"])
    log(f"comments_in_window={in_window} sha256_match={str(match).lower()} ({sha(d['body'])[:12]}…)")
    ev = {"event": "approved" if rc == 0 and in_window == 1 and match else "failed", "id": did,
          "grant_opened": opened, "grant_closed": closed, "grant_open_s": round(t_open - t0, 2) if t_open else None,
          "grant_seconds": round(t_close - (t_open or t0), 2), "revert_ok": rc2 == 0,
          "comments_in_window": in_window, "sha256_approved": sha(d["body"]), "sha256_match": match,
          "comment_url": after[2], "result": posted.splitlines()[-1] if posted else ""}
    append(ev)
    return ev


def reject(did):
    if did not in drafts():
        raise KeyError(did)
    ev = {"event": "rejected", "id": did, "ts": now()}
    append(ev)
    return ev


PAGE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>Repo Sitter desk</title>
<style>body{font:16px -apple-system,system-ui,sans-serif;margin:0;background:#0f1115;color:#e6e6e6}
h1{font-size:18px;padding:14px 16px;margin:0;border-bottom:1px solid #2a2d34}.d{margin:12px;padding:12px;border:1px solid #2a2d34;border-radius:10px;background:#171a20}
.m{color:#9aa0a6;font-size:13px}pre{white-space:pre-wrap;font:14px ui-monospace,monospace;background:#0f1115;padding:10px;border-radius:8px}
button{font-size:16px;padding:10px 18px;border-radius:8px;border:0;margin-right:8px}.a{background:#2ea043;color:#fff}.r{background:#3a3f4b;color:#fff}
.s{font-size:13px;padding:2px 8px;border-radius:99px;background:#2a2d34}</style>
<h1>Repo Sitter &middot; drafts awaiting approval</h1>%s
<script>async function act(a,id){const r=await fetch('/'+a+'/'+id,{method:'POST'});alert((await r.json()).msg);location.reload()}</script>"""


def render():
    rows = []
    for d in sorted(drafts().values(), key=lambda x: x["ts"], reverse=True):
        btn = (f"<button class=a onclick=\"act('approve','{d['id']}')\">Approve &amp; post</button>"
               f"<button class=r onclick=\"act('reject','{d['id']}')\">Reject</button>") if d["status"] in ("pending", "failed") else ""
        extra = f" &middot; grant {d['grant_seconds']}s" if "grant_seconds" in d else ""
        rows.append(f"<div class=d><div class=m>{html.escape(d['repo'])} #{d['issue']} &middot; {d['id']} &middot; "
                    f"<span class=s>{d['status']}</span>{extra}</div><pre>{html.escape(d['body'])}</pre>{btn}</div>")
    return PAGE % ("".join(rows) or "<p style='padding:16px'>No drafts.</p>")


class BoxAPI(BaseHTTPRequestHandler):
    def _j(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        if self.path != "/v1/drafts":
            return self._j(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            ev = add_draft(json.loads(self.rfile.read(min(n, 16384))))
            log(f"draft {ev['id']} queued for #{ev['issue']}")
            self._j(201, {"id": ev["id"], "status": "pending"})
        except Exception as e:
            self._j(400, {"error": str(e)})

    def do_GET(self):
        self._j(404, {"error": "not found"})

    def log_message(self, *a):
        pass


class UI(BoxAPI):
    def do_GET(self):
        if self.path == "/api/drafts":
            return self._j(200, list(drafts().values()))
        b = render().encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        parts = self.path.strip("/").split("/")
        if len(parts) == 2 and parts[0] in ("approve", "reject"):
            try:
                ev = approve(parts[1]) if parts[0] == "approve" else reject(parts[1])
                return self._j(200, {"msg": f"{parts[0]}d {parts[1]}: {ev.get('result', '')} {ev.get('grant_seconds', '')}", **ev})
            except Exception as e:
                return self._j(400, {"msg": str(e)})
        self._j(404, {"msg": "not found"})


def serve():
    box = ThreadingHTTPServer((os.environ.get("DESK_BOX_BIND", "127.0.0.1"), 18090), BoxAPI)
    ui = ThreadingHTTPServer((os.environ.get("DESK_UI_BIND", "127.0.0.1"), 18090), UI)
    threading.Thread(target=box.serve_forever, daemon=True).start()
    log(f"box API on {box.server_address}, UI on {ui.server_address}, ledger {LEDGER}")
    ui.serve_forever()


def _term(*_):
    raise SystemExit("SIGTERM")  # unwinds through approve()'s finally, so an open grant is always revoked


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _term)
    a = sys.argv[1:] or ["serve"]
    if a[0] == "serve":
        serve()
    elif a[0] == "list":
        for d in drafts().values():
            print(f"{d['id']}  #{d['issue']:<3} {d['status']:<9} {d['body'][:70]!r}")
    elif a[0] == "approve":
        print(json.dumps(approve(a[1])))
    elif a[0] == "reject":
        print(json.dumps(reject(a[1])))
    elif a[0] == "clear":
        if os.path.exists(LEDGER):
            os.rename(LEDGER, LEDGER + "." + str(int(time.time())) + ".bak")
        print("ledger cleared")
