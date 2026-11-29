#!/usr/bin/env bash
# Runs on the server after GitHub Actions uploaded a fresh build to /srv/slimmekoppen.
set -euo pipefail
cd /srv/slimmekoppen

# --- Python agent: (re)install deps only when requirements.txt changed
cd agent
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
REQ_HASH=$(sha256sum requirements.txt | cut -d' ' -f1)
if [ "$(cat .venv/.req-hash 2>/dev/null || true)" != "$REQ_HASH" ]; then
  echo "📦 installing agent requirements (first time takes a while: docling + chromium)"
  # CPU-only torch keeps docling's footprint small
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
  .venv/bin/crawl4ai-setup || .venv/bin/python -m playwright install --with-deps chromium
  echo "$REQ_HASH" > .venv/.req-hash
fi
cd ..

chown -R www-data:www-data /srv/slimmekoppen

for svc in slimmekoppen-agent slimmekoppen-web; do
  if systemctl cat "$svc.service" >/dev/null 2>&1; then
    systemctl restart "$svc"
  else
    echo "⚠️  $svc.service not installed yet — see README → Deployment"
  fi
done

sleep 4
for svc in slimmekoppen-agent slimmekoppen-web; do
  if systemctl is-active --quiet "$svc"; then echo "✅ $svc running"; else journalctl -u "$svc" -n 40 --no-pager; exit 1; fi
done
curl -fsS http://127.0.0.1:8010/health && echo
