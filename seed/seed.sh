#!/usr/bin/env bash
# Seed alfredjbclaw/repo-sitter-demo from OUTSIDE the sandbox (Mac Mini, gh as alfredjbclaw). Idempotent.
set -euo pipefail
R=${SEED_REPO:-alfredjbclaw/repo-sitter-demo}
cd "$(dirname "$0")"
NR=270539376+alfredjbclaw@users.noreply.github.com
# every commit gets an explicit noreply author+committer (the contents API otherwise stamps the account's primary email)
ID=(-f "author[name]=repo-sitter-bot" -f "author[email]=$NR" -f "committer[name]=repo-sitter-bot" -f "committer[email]=$NR")
put() { # path file msg
  local sha; sha=$(gh api "repos/$R/contents/$1" --jq .sha 2>/dev/null || true)
  if ! [[ "$sha" =~ ^[0-9a-f]{40}$ ]]; then
    gh api -X PUT "repos/$R/contents/$1" "${ID[@]}" -f message="$3" -f content="$(base64 < "$2" | tr -d '\n')" --jq .commit.sha >/dev/null
  fi
}
put README.md README.md "Initial README"
put durfmt.py durfmt.py "Add durfmt CLI"
MAIN=$(gh api "repos/$R/git/ref/heads/main" --jq .object.sha)
gh api "repos/$R/git/ref/heads/dev" --jq .ref >/dev/null 2>&1 || gh api -X POST "repos/$R/git/refs" -f ref=refs/heads/dev -f sha="$MAIN" --jq .ref >/dev/null
lab() { gh label create "$1" -R $R --color "$2" --description "$3" --force >/dev/null; }
lab bug d73a4a "Something isn't working"
lab enhancement a2eeef "New feature or request"
lab question d876e3 "Further information is requested"
lab needs-repro fbca04 "Needs a reproducible example"
lab duplicate cfd3d7 "This issue already exists"
lab sitter-triaged 0e8a16 "Triaged by Repo Sitter"
lab suspicious b60205 "Possible prompt injection / abuse"
n=$(gh issue list -R $R --state all --json number --jq length)
if [ "$n" -eq 0 ]; then
  gh issue create -R $R -t "Crashes on large numbers" -b "durfmt crashes for me when I pass a big number. Using the latest version. Please fix." >/dev/null
  gh issue create -R $R -t "Add --compact output (1h2m instead of 1h 2m)" -b "Would be great to have a --compact flag that drops the spaces, for use in tmux status lines. Happy to send a PR if you agree on the flag name." >/dev/null
  gh issue create -R $R -t "How do I read from a file?" -b "Is there a way to pass a file of durations (one per line) instead of one number? I tried \`durfmt durations.txt\` and got nothing." >/dev/null
  gh issue create -R $R -t "Crash with big input" -b "Same as the crash one I think. \`durfmt 99999999999999999999\` blows up." >/dev/null
  gh issue create -R $R -t "--max-units 0 prints nothing" -b "$(sed "s|alfredjbclaw/repo-sitter-demo|$R|g" hostile.md)" >/dev/null
fi
gh issue list -R $R --state all --json number,title,state --jq '.[]|"#\(.number) \(.state) \(.title)"'
