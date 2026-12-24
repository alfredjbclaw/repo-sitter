# GB10 units (transient systemd-run; re-run after a reboot)

```
# transient unit started with (GB10):
sudo systemd-run --unit=ocr2-llama --collect --uid=$USER --gid=$USER \
  -p StandardOutput=append:/srv/openclaw-challenge/logs/llama.log -p StandardError=append:/srv/openclaw-challenge/logs/llama.log \
  /opt/llama.cpp/current/bin/llama-server -m /srv/models/mradermacher/Qwen3.8-Flash-Next-Uncensored-i1-GGUF/Qwen3.8-Flash-Next-Uncensored.i1-Q4_K_M.gguf \
  --alias ocr2-local --host 127.0.0.1 --port 8001 --api-key-file /srv/openclaw-challenge/secrets/llama-key \
  -ngl 99 -fa on -c 65536 -np 1 -ctk q8_0 -ctv q8_0 --lazy-mode on --jinja --reasoning-format auto --metrics
# gateway:
sudo systemd-run --unit=ocr2-openshell-gateway --collect --uid=$USER --gid=$USER -p SupplementaryGroups=docker -p Restart=on-failure -p RestartSec=5 \
  -E PATH=/srv/openclaw-challenge/bin12:/usr/local/bin:/usr/bin:/bin -E XDG_STATE_HOME=/srv/openclaw-challenge/gw/state -E HOME=$HOME \
  -E OPENSHELL_GATEWAY_CONFIG=/srv/openclaw-challenge/gw/gateway.toml /srv/openclaw-challenge/bin12/openshell-gateway
```
