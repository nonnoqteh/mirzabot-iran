# MirzaBot Iran

[![Installer checks](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml/badge.svg)](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml) · [Releases](https://github.com/nonnoqteh/mirzabot-iran/releases) · [Security](SECURITY.md)

Connect an Ubuntu server in Iran to Telegram, then continue with the [original MirzaBot installer](https://github.com/mahdiMGF2/mirzabot). This independent helper checks PHP availability and sets up an optional Xray tunnel. MirzaBot manages the domain, bot credentials, webhook, database and application updates.

> **Existing Docker users** — Stay on [legacy-docker](https://github.com/nonnoqteh/mirzabot-iran/tree/legacy-docker). Avoid `mirza self-update` and pulling `main` on a Docker installation. See [Docker installations](#docker-installations) below.

## Install

Use a fresh **Ubuntu 24.04 LTS** server with systemd, curl and an interactive root SSH session. Point a dedicated domain at the server. Keep TCP 80 and 443 free and reachable. GitHub and package repositories must be accessible directly.

Review [official.sh](official.sh), [connect.py](connect.py) and the [upstream installer](https://github.com/mahdiMGF2/mirzabot/blob/main/install.sh) before running as root. This command follows the current main branch.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash
```

1. The helper checks for PHP 8.5.12+ or 8.4.27+ packages. Availability can change. MirzaBot installs PHP.
2. Paste a VLESS XHTTP REALITY link or press Enter for direct access. **The link is visible on screen.** Keep terminal recordings private.
3. In tunnel mode, read the routing notice and press Enter to enable it. After the HTTPS checks, press Enter to start the official installer. Type `n` at either confirmation to cancel.
4. Choose Install in MirzaBot. Enter your domain, BotFather token and administrator ID there. Send `/start` to the bot and use `/panel` in Telegram to configure the store.

The native flow was tested on Ubuntu 24.04.4 amd64 with Mirza Pro 0.9.5 and PHP 8.5.13. Ubuntu 26.04 needs compatible packages. Our test found only PHP 8.5.4. Arm64 still needs an end-to-end installation test.

## Manage

Run as root. Tunnel mode installs `mirza-connect`. Direct mode skips it.

| Command | Action |
|---|---|
| `mirza` | Open the original menu for bot updates, backups and recovery. |
| `mirza-connect status` | Test the tunnel and host route to Telegram. |
| `mirza-connect change` | Enter a visible replacement link or reactivate the tunnel. |
| `mirza-connect check` | Check PHP availability. |
| `mirza-connect official` | Resume before the official installer starts. Afterwards use `mirza`. |
| `mirza-connect update` | Review the diff summary and fast-forward a clean checkout to main. |
| `mirza-connect update-xray` | Install the connector's pinned Xray release after verifying the archive. Restart only an active tunnel and restore the old binary if checks fail. |
| `mirza-connect disable` | Stop routing and retain the saved link. |
| `mirza-connect uninstall` | Type `REMOVE` to delete the connector, saved link and managed routing. MirzaBot and its database stay installed. |

For a native connector installed before v1.0.0, first review changes with `cd /opt/mirza-connect && git fetch origin main && git diff --stat HEAD FETCH_HEAD`. On a clean main branch, run `git merge --ff-only FETCH_HEAD` from that directory. Use `mirza-connect update` before `mirza-connect update-xray` to get a newer pin. Neither command updates MirzaBot.

## Troubleshooting

- **PHP check failed** — Check repository access and package versions. Retry with `python3 -I /opt/mirza-connect/connect.py check`. On a fresh host rerun the install command after fixing the issue.
- **Tunnel unavailable** — Check `journalctl -u mirza-connect-xray -n 25 --no-pager` privately. Retry with `mirza-connect change`. Check routing after firewall or DNS changes.
- **Bot silent** — Outbound HTTPS and inbound webhooks are separate. Check DNS, TLS, port 443 and webhook errors in `mirza`.

## Docker installations

Back up first. On an existing clean Docker checkout, review the [archived version](https://github.com/nonnoqteh/mirzabot-iran/blob/legacy-docker/DOCKER.md) and switch only if the checkout can fast-forward.

```bash
cd /opt/mirzabot-iran && test -z "$(git status --porcelain)" &&
git fetch origin legacy-docker && git merge-base --is-ancestor HEAD FETCH_HEAD &&
git switch -c legacy-docker FETCH_HEAD
```

Keep using the local Docker manager on that branch. The archived bootstrap and self-updater target main. Do not run them. No automatic migration is provided.

[License](LICENSE) · [Attribution](NOTICE)
