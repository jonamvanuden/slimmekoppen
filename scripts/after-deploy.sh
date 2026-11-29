#!/usr/bin/env bash
# Runs on the server after GitHub Actions uploaded a fresh build to /srv/slimmekoppen.
# Idempotent: on the first run it also does the one-time setup (database, .env, systemd, nginx, TLS).
set -euo pipefail
ROOT=/srv/slimmekoppen
DOMAIN=slimmekoppenzonderkoppijn.nl
cd "$ROOT"

rand() { head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 32; }

# ------------------------------------------------------------------ database + agent .env (first run only)
if [ ! -f agent/.env ]; then
  echo "🔧 first run: creating database and agent/.env"
  DB_PASS=$(rand)
  if command -v psql >/dev/null 2>&1; then
    sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='slimmekoppen'" | grep -q 1 \
      && sudo -u postgres psql -qc "ALTER ROLE slimmekoppen WITH LOGIN PASSWORD '$DB_PASS'" \
      || sudo -u postgres psql -qc "CREATE ROLE slimmekoppen WITH LOGIN PASSWORD '$DB_PASS'"
    sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='slimmekoppen'" | grep -q 1 \
      || sudo -u postgres createdb -O slimmekoppen slimmekoppen
    DB_URL="postgresql://slimmekoppen:$DB_PASS@127.0.0.1:5432/slimmekoppen"
  else
    echo "⚠️  PostgreSQL not found — agent will use in-memory storage until DATABASE_URL is set"
    DB_URL=""
  fi
  sed -e "s|^DATABASE_URL=.*|DATABASE_URL=$DB_URL|" \
      -e "s|^IP_SALT=.*|IP_SALT=$(rand)|" \
      -e "s|^ADMIN_TOKEN=.*|ADMIN_TOKEN=$(rand)|" \
      agent/.env.example > agent/.env
  chmod 600 agent/.env
fi

# ------------------------------------------------------------------ Python deps (only when requirements change)
cd agent
[ -d .venv ] || python3 -m venv .venv
REQ_HASH=$(sha256sum requirements.txt | cut -d' ' -f1)
if [ "$(cat .venv/.req-hash 2>/dev/null || true)" != "$REQ_HASH" ]; then
  echo "📦 installing agent requirements (first time takes a while: docling + chromium)"
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
  echo "$REQ_HASH" > .venv/.req-hash
fi
# Headless browser for Crawl4AI, in a path the www-data service user can read
if [ ! -d .playwright ]; then
  PLAYWRIGHT_BROWSERS_PATH=$ROOT/agent/.playwright .venv/bin/python -m playwright install --with-deps chromium
fi
cd ..

# ------------------------------------------------------------------ systemd units
changed=0
for svc in slimmekoppen-agent slimmekoppen-web; do
  if ! cmp -s "deploy/$svc.service" "/etc/systemd/system/$svc.service"; then
    cp "deploy/$svc.service" "/etc/systemd/system/$svc.service"
    changed=1
  fi
done
if [ "$changed" = 1 ]; then
  systemctl daemon-reload
  systemctl enable slimmekoppen-agent slimmekoppen-web >/dev/null 2>&1
fi

# ------------------------------------------------------------------ nginx + TLS
if [ ! -f /etc/nginx/sites-available/slimmekoppen ]; then
  echo "🌐 installing nginx site for $DOMAIN"
  cp deploy/nginx-slimmekoppen.conf /etc/nginx/sites-available/slimmekoppen
  ln -sf ../sites-available/slimmekoppen /etc/nginx/sites-enabled/slimmekoppen
  nginx -t && systemctl reload nginx
fi
# TLS: retried on every deploy until it succeeds (needs DNS pointing here)
if command -v certbot >/dev/null 2>&1 && [ ! -d "/etc/letsencrypt/live/$DOMAIN" ]; then
  certbot --nginx -n --redirect --agree-tos --register-unsafely-without-email -d "$DOMAIN" -d "www.$DOMAIN" \
    || certbot --nginx -n --redirect --agree-tos --register-unsafely-without-email -d "$DOMAIN" \
    || echo "⚠️  certbot failed — does $DOMAIN point to this server yet? It is retried on the next deploy."
fi

# domain changed from slimmekoppen.nl to $DOMAIN
if grep -q 'server_name slimmekoppen.nl' /etc/nginx/sites-available/slimmekoppen; then
  cp deploy/nginx-slimmekoppen.conf /etc/nginx/sites-available/slimmekoppen
  nginx -t && systemctl reload nginx
  command -v certbot >/dev/null 2>&1 && [ ! -d "/etc/letsencrypt/live/$DOMAIN" ] && {
    certbot --nginx -n --redirect --agree-tos --register-unsafely-without-email -d "$DOMAIN" -d "www.$DOMAIN" \
      || certbot --nginx -n --redirect --agree-tos --register-unsafely-without-email -d "$DOMAIN" \
      || echo "⚠️  certbot failed — does $DOMAIN point to this server yet? It is retried on the next deploy."
  }
fi

# web moved from port 3010 (taken on this server) to 3047
if grep -q '127.0.0.1:3010' /etc/nginx/sites-available/slimmekoppen; then
  sed -i 's/127.0.0.1:3010/127.0.0.1:3047/' /etc/nginx/sites-available/slimmekoppen
  nginx -t && systemctl reload nginx
fi

chown -R www-data:www-data "$ROOT"

# ------------------------------------------------------------------ restart + health check
systemctl restart slimmekoppen-agent slimmekoppen-web
sleep 6
for svc in slimmekoppen-agent slimmekoppen-web; do
  if systemctl is-active --quiet "$svc"; then echo "✅ $svc running"; else journalctl -u "$svc" -n 40 --no-pager; exit 1; fi
done
curl -fsS http://127.0.0.1:8010/health && echo
grep -q '^DEEPINFRA_API_KEY=.\+' agent/.env || echo "⚠️  DEEPINFRA_API_KEY is empty in $ROOT/agent/.env — the demo will fail until you add it (then: systemctl restart slimmekoppen-agent)"
