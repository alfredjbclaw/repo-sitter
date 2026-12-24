#!/usr/bin/env bash
# Live OpenShell decisions for ocr2-sitter: ALLOWED green, DENIED red. Ctrl-C to stop.
source "$(dirname "$0")/common.sh"
hdr "openshell logs $SB --tail --source sandbox  (HTTP/NET decisions)"
openshell logs $SB --tail -n 0 --source sandbox 2>/dev/null | stdbuf -oL grep -E 'HTTP:|NET:REFUSE|NET:DENY' | stdbuf -oL grep -v 17670 | while IFS= read -r l; do
  printf '%s\n' "$l" | ocsf_fmt
done
