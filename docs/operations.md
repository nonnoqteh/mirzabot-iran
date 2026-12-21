# Operations and recovery

Run commands as root from `/opt/mirzabot-iran`. Keep that directory under root control because systemd executes its code.

| Command | Purpose |
|---|---|
| `python3 manage.py status` | Check containers, bot identity, pending updates, errors and scheduled jobs |
| `python3 manage.py password` | Reset the web admin password |
| `python3 manage.py backup` | Create a compressed SQL snapshot |
| `python3 manage.py verify` | Restore a new snapshot in a temporary database |
| `python3 manage.py up` | Rebuild with saved settings and verify tables |
| `python3 manage.py stop` and `python3 manage.py start` | Stop or start this stack while preserving volumes |
| `systemctl list-timers 'mirza-ir-*'` | Check the schedules |

## Private files

Keep `/var/lib/mirza-ir` at mode 700. Container users need access to selected files inside it. The bot token and database password are in `app/config.json`. Private proxy settings are in `xray.json`. To rotate a token, revoke the old one, edit the token field locally and run `up` and `publish`. Recreate the proxy container after replacing the Xray configuration so the bind mount uses the new file.

## Backups

Keep encrypted off-server copies of `/var/lib/mirza-ir/backups`, the private state directory, storage volume, installer revision, UPSTREAM and external Caddy settings. Stop the job timer before copying queues. Never run `down -v` on a live installation.

Run `verify` for a restore drill. To restore an older backup, use a separate server with an empty database. Restore the matching installer version and private state. Keep timers and webhook registration disabled on the test server. Create the external network named in compose.env first. Use only a trusted SQL file.

```bash
cd /opt/mirzabot-iran
set -o pipefail
dc() { docker compose --env-file /var/lib/mirza-ir/compose.env -f compose.yaml "$@"; }
dc up -d --wait db
gzip -t /secure/backup.sql.gz &&
gzip -dc /secure/backup.sql.gz | dc exec -T db sh -ec 'export MYSQL_PWD="$(cat /run/user-password)"; exec mariadb -u mirza mirza'
dc exec -T db sh -ec 'export MYSQL_PWD="$(cat /run/user-password)"; mariadb -u mirza mirza -e "SHOW TABLES"'
```

After restoring storage, check settings, administrator access and data. Keep only one scheduler active during migration.

## Troubleshooting

- **getMe failed**. Check direct connectivity or your XHTTP link, DNS, clock and token. Redact secrets and raw inspection output before sharing logs.
- **TLS failure**. Check A and AAAA records, system time, certificate and inbound ports 80 and 443. Keep certificate verification enabled.
- **403 or 405**. Anonymous POST and GET requests to the webhook should return 403 and 405 respectively. If Telegram receives 403, check the Caddy name, original client IP and secret. A second proxy or CDN can change the IP.
- **502**. Check Apache and the shared network. A working health endpoint only confirms Caddy.
- **Different webhook URL**. Save the original configuration before migration. To roll back, register the previous URL and secret from the original installation.
- **Resource limits**. Check `free -h`, `docker stats --no-stream` and `df -h /`. After adding memory, retry the build with `python3 manage.py up`.
- **Maintenance**. Run `systemctl disable --now mirza-ir-tick.timer mirza-ir-backup.timer` and then `python3 manage.py stop`. Telegram keeps the registered webhook.
