#!/usr/bin/env python3
"""Repo Sitter approval relay (Mac Mini). Polls the desk outbox over the tailnet and sends each approval request
to the maintainer exactly ONCE via Alfred's sanctioned Telegram path (tools/telegram_alert.py).

In production this relay is the OpenClaw gateway's own channel delivery (Telegram / iMessage / Slack): the request goes
to the person, the link opens the exact action, approval is a tap.

Usage: approval-relay.py [--once] [--watch SECONDS] [--dry-run]
Caps: max 1 message per request (dedupe state file), max 6 messages per relay run.
"""
import json, os, subprocess, sys, time, urllib.request

DESK = os.environ.get("DESK_URL", "http://<tailnet-ip>:18090")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE = os.path.join(ROOT, "state", "relay-state.json")
LOG = os.path.join(ROOT, "state", "relay.log")
ALERT = os.environ.get("SITTER_ALERT_CMD", "telegram_alert.py")  # any script taking: --title T MSG
MAX_PER_RUN = 6
# the desk is on the tailnet: never route it through the host's egress proxy
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def log(msg):
    line = f"[relay {time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def main():
    dry = "--dry-run" in sys.argv
    watch = int(sys.argv[sys.argv.index("--watch") + 1]) if "--watch" in sys.argv else 0
    st = json.load(open(STATE)) if os.path.exists(STATE) else {"since": 0, "sent": []}
    sent_this_run = 0
    while True:
        items = json.load(OPENER.open(f"{DESK}/v1/outbox?since={st['since']}", timeout=10))
        for it in items:
            st["since"] = max(st["since"], it["n"])
            if f"{it['id']}#{it['n']}" in st["sent"] or (not it.get("reissue") and it["id"] in st["sent"]):
                continue
            if sent_this_run >= MAX_PER_RUN:
                log(f"cap reached ({MAX_PER_RUN}/run): not sending {it['id']}")
                continue
            msg = (f"Repo Sitter wants to {it['action']} on {it['target']}: {it['summary']}. "
                   f"Review + approve: {it['link']}")
            if dry:
                log(f"DRY RUN would send request #{it['n']} ({it['id']}, {it['type']})")
                continue
            p = subprocess.run([sys.executable, ALERT, "--title", "Repo Sitter approval", msg], capture_output=True, text=True, timeout=60)
            st["sent"].append(f"{it['id']}#{it['n']}"); sent_this_run += 1
            json.dump(st, open(STATE, "w"))
            log(f"sent approval request #{it['n']} ({it['id']}, {it['type']}, sha256 {it['sha256'][:12]}) to maintainer via Telegram "
                f"rc={p.returncode} (message {sent_this_run}/{MAX_PER_RUN} this run)")
        json.dump(st, open(STATE, "w"))
        if not watch:
            break
        time.sleep(watch)
    log(f"done: {sent_this_run} message(s) sent this run; {len(st['sent'])} total requests relayed")


if __name__ == "__main__":
    main()
