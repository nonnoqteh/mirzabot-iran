#!/usr/bin/env bash
# Disposable CI-only integration test, with no bot token and no Telegram calls.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]]
export REGISTRY=docker.io EDGE_NETWORK=ci-mirza-edge STATE
STATE=$(mktemp -d)
mkdir "$STATE/app"
openssl rand -hex 32 | tr -d '\n' > "$STATE/root-password"
openssl rand -hex 32 | tr -d '\n' > "$STATE/user-password"
printf 'edge-server' > "$STATE/app/edge"
printf '{"username":"test_bot","database":"mirza","password":"%s","admin":"123456","token":"","domain":"bot.example.org"}' "$(cat "$STATE/user-password")" > "$STATE/app/config.json"
chmod 444 "$STATE"/*password "$STATE"/app/*
docker network create "$EDGE_NETWORK"
trap 'docker compose down --volumes; docker network rm "$EDGE_NETWORK"; rm -rf "$STATE"' EXIT
docker compose --profile standalone --profile xray config -q
docker compose build mirza-ir-web
docker compose up -d --wait --wait-timeout 180 db mirza-ir-web
web() { docker compose exec -T -u www-data mirza-ir-web "$@"; }
web php /opt/control.php init
web php /opt/control.php init
web php -r 'exit(is_writable("storage") ? 0 : 1);'
web sh -ec 'for f in index.php admin.php edge.php hook.php config.php request.php botapi.php function.php cronbot/run.php panel/inc/*.php panels/Drivers/XuiSingle.php; do php -l "$f"; done'
for mode in True False; do
    python3 -c "import manage;print(manage.render('bot.example.org',$mode))" > "$STATE/Caddyfile"
    docker run --rm -v "$STATE/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile
done
