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

# settings added to .env.example after the first install: append them (empty) so they are easy to fill in
added=""
while IFS= read -r line; do
  key="${line%%=*}"
  case "$line" in ''|'#'*) continue ;; esac
  grep -q "^$key=" agent/.env || { echo "$key=" >> agent/.env; added="$added $key"; }
done < agent/.env.example
[ -n "$added" ] && echo "ℹ️  new settings in agent/.env:$added"

# /beheer login: generate a password once if none is set (never printed — read it from agent/.env)
envget() { grep "^$1=" agent/.env | tail -1 | cut -d= -f2-; }
envset() { if grep -q "^$1=" agent/.env; then sed -i "s|^$1=.*|$1=$2|" agent/.env; else echo "$1=$2" >> agent/.env; fi; }
[ -n "$(envget ADMIN_USER)" ] || envset ADMIN_USER admin
if [ -z "$(envget ADMIN_PASSWORD)" ]; then
  envset ADMIN_PASSWORD "$(rand | head -c 20)"
  echo "🔑 generated a /beheer password — see ADMIN_USER / ADMIN_PASSWORD in $ROOT/agent/.env"
elif [ "$(envget ADMIN_PASSWORD | tr -d '\r\n' | wc -c)" -lt 8 ]; then
  echo "⚠️  ADMIN_PASSWORD is shorter than 8 characters — /beheer login is disabled until you make it longer"
fi
# the one-click wizard uses one run for step 1 plus one per demo: the old limit of 5/hour is too tight
case "$(envget RUNS_PER_IP_PER_HOUR)" in 1|2|3|4|5|6|7|8|9|10) envset RUNS_PER_IP_PER_HOUR 20; echo "ℹ️  RUNS_PER_IP_PER_HOUR raised to 20 for the demo wizard" ;; esac
case "$(envget ADMIN_TOKEN)" in ''|CHANGE_ME*) envset ADMIN_TOKEN "$(rand)" ;; esac

# the web app needs the login, the internal admin secret and where the agent lives
# (the web service also reads agent/.env directly; this file only adds what the web needs on top)
echo "AGENT_URL=http://127.0.0.1:8010" > web/.env
sed -i 's/\r$//' agent/.env   # .env edited on Windows: strip CR so passwords match
chmod 600 web/.env agent/.env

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
# Subdomains = skins (sanne/henk/noor). Make sure nginx answers for all of them.
if ! grep -q '\*\.slimmekoppenzonderkoppijn.nl' /etc/nginx/sites-available/slimmekoppen; then
  sed -i 's/server_name slimmekoppenzonderkoppijn.nl[^;]*;/server_name slimmekoppenzonderkoppijn.nl *.slimmekoppenzonderkoppijn.nl;/' /etc/nginx/sites-available/slimmekoppen
  nginx -t && systemctl reload nginx
fi

# TLS for every name that already resolves; re-run (expanding the cert) whenever that set grows.
if command -v certbot >/dev/null 2>&1; then
  NAMES=""
  for n in "$DOMAIN" "www.$DOMAIN" "sanne.$DOMAIN" "henk.$DOMAIN" "noor.$DOMAIN" "felix.$DOMAIN"; do
    getent hosts "$n" >/dev/null 2>&1 && NAMES="$NAMES $n"
  done
  NAMES="${NAMES# }"
  if [ -z "$NAMES" ]; then
    echo "⚠️  no DNS records for $DOMAIN yet — HTTPS is set up on a later deploy"
  elif [ "$NAMES" != "$(cat "$ROOT/.tls-names" 2>/dev/null || true)" ]; then
    ARGS=""; for n in $NAMES; do ARGS="$ARGS -d $n"; done
    if certbot --nginx -n --redirect --agree-tos --register-unsafely-without-email --expand --cert-name slimmekoppen $ARGS; then
      echo "$NAMES" > "$ROOT/.tls-names"
      echo "🔒 HTTPS for: $NAMES"
    else
      echo "⚠️  certbot failed for: $NAMES — retried on the next deploy"
    fi
  fi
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
grep -q '^GOOGLE_PLACES_API_KEY=.\+' agent/.env || echo "ℹ️  GOOGLE_PLACES_API_KEY is empty — the reviews demo only works with pasted reviews until you add it"
grep -qE '^(SMTP_HOST|LEAD_WEBHOOK_URL)=.+' agent/.env || echo "⚠️  no lead notification configured (SMTP_* or LEAD_WEBHOOK_URL) — new leads only show up on /beheer"
grep -q '^DEEPINFRA_API_KEY=.\+' agent/.env || echo "⚠️  DEEPINFRA_API_KEY is empty in $ROOT/agent/.env — the demo will fail until you add it (then: systemctl restart slimmekoppen-agent)"

# ------------------------------------------------------------------ verify nginx routing per (sub)domain (works before DNS)
echo "🔎 nginx: $(grep -m1 -o 'server_name[^;]*' /etc/nginx/sites-available/slimmekoppen)"
for n in "$DOMAIN" "www.$DOMAIN" "sanne.$DOMAIN" "henk.$DOMAIN" "noor.$DOMAIN" "felix.$DOMAIN"; do
  # follow the http→https redirect, but keep talking to this server
  got=$(curl -sL -m 10 --resolve "$n:80:127.0.0.1" --resolve "$n:443:127.0.0.1" "http://$n/" | grep -o 'data-skin="[a-z]*"' | head -1 || true)
  api=$(curl -sL -m 10 -o /dev/null -w '%{http_code}' --resolve "$n:80:127.0.0.1" --resolve "$n:443:127.0.0.1" "http://$n/agent/health" || true)
  dns=$(getent ahostsv4 "$n" | awk 'NR==1{print $1}')
  cert=$(echo | timeout 8 openssl s_client -servername "$n" -connect 127.0.0.1:443 2>/dev/null | openssl x509 -noout -ext subjectAltName 2>/dev/null | grep -o "DNS:$n" || true)
  echo "   $n → ${got:-NO SKIN} · api $api · dns ${dns:-NONE} · https ${cert:+ok}"
done

# ------------------------------------------------------------------ verify the admin dashboard renders (logged in)
unq() { sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/"; }
SESSION=$(printf 'slimmekoppen|%s|%s' "$(envget ADMIN_USER | unq)" "$(envget ADMIN_PASSWORD | unq)" | sha256sum | cut -d' ' -f1)
ADMIN_OK=1
[ "$(envget ADMIN_PASSWORD | unq | wc -c)" -ge 9 ] || ADMIN_OK=0
[ "$ADMIN_OK" = 1 ] && for path in /beheer /beheer/demos /beheer/aanvragen /beheer/aanvragen/csv; do
  code=$(curl -s -o /tmp/sk-admin.html -w '%{http_code}' -H "Cookie: sk_admin=$SESSION" "http://127.0.0.1:3047$path")
  if [ "$code" = 200 ] && ! grep -q 'name="password"' /tmp/sk-admin.html; then echo "   $path → ok (logged in)"; else echo "   $path → FAILED ($code)"; exit 1; fi
done
[ "$ADMIN_OK" = 1 ] || { echo "   (admin dashboard check skipped: password too short)"; exit 0; }
curl -s -H "Cookie: sk_admin=$SESSION" http://127.0.0.1:3047/beheer/demos > /tmp/sk-admin.html
rid=$(grep -o 'href="/beheer/demos/[A-Za-z0-9_-]*"' /tmp/sk-admin.html | head -1 | cut -d/ -f4 | tr -d '"' || true)
if [ -n "$rid" ]; then
  code=$(curl -s -o /dev/null -w '%{http_code}' -H "Cookie: sk_admin=$SESSION" "http://127.0.0.1:3047/beheer/demos/$rid")
  [ "$code" = 200 ] && echo "   /beheer/demos/<id> → ok" || { echo "   demo detail FAILED ($code)"; exit 1; }
fi
rm -f /tmp/sk-admin.html

# ------------------------------------------------------------------ how fast is the language model right now?
cd "$ROOT/agent" && timeout 120 .venv/bin/python - <<'PY' || true
import asyncio, os, time
for line in open(".env", encoding="utf-8"):  # same values the service gets via EnvironmentFile
    k, sep, v = line.strip().partition("=")
    if sep and k and not k.startswith("#"):
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
from app.config import settings
from app.llm import LLM
async def main():
    print(f"   LLM model: {settings.model} · fast model: {settings.fast_model or '(same)'}")
    llm = LLM()
    for fast in (False, True) if settings.fast_model else (False,):
        t = time.monotonic()
        try:
            out = await llm.chat("Schrijf 120 woorden over een schoonmaakbedrijf in Utrecht.", max_tokens=220, fast=fast)
            dt = time.monotonic() - t
            print(f"   LLM probe ({'fast' if fast else 'main'}): {dt:.1f}s for ~{len(out.split())} words ≈ {len(out.split()) * 1.6 / dt:.0f} tokens/s")
        except Exception as e:
            print(f"   LLM probe failed: {e}")
    await llm.aclose()
asyncio.run(main())
PY
cd "$ROOT"

# ------------------------------------------------------------------ probe the public opportunity sources from this server
cd "$ROOT/agent" && timeout 60 .venv/bin/python - <<'PY' || true
import asyncio, httpx
from app.tools import tenders as T
async def main():
    async with httpx.AsyncClient(headers={"User-Agent": T.UA, "Accept": "application/json"}, timeout=20) as c:
        items, total = await T.tenderned(c, "schoonmaak")
        print(f"   probe TenderNed 'schoonmaak': {total} publicaties, {len(items)} open" + (f" — e.g. {items[0].title[:60]} (sluit {items[0].deadline})" if items else ""))
        for country, kw, cpv, lang in (("NLD", ["schoonmaak"], ["90910000"], "nld"), ("DEU", ["Reinigung"], ["90910000"], "deu")):
            items, total, q = await T.ted(c, country, kw, cpv, lang)
            print(f"   probe TED {country}: {len(items)} items (total {total}) query={q!r}" + (f" — e.g. {items[0].title[:60]} | {items[0].buyer[:40]} | {items[0].deadline}" if items else ""))
asyncio.run(main())
PY
cd "$ROOT"
