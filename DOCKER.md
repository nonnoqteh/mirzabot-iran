# MirzaBot Iran - Docker edition

An independent installer for [MirzaBot](https://github.com/mahdiMGF2/mirzabot) on Ubuntu servers in Iran. It runs PHP, MariaDB and Caddy with Docker Compose. Telegram API requests can use a direct connection or your own VLESS XHTTP REALITY proxy.

[Automated checks](https://github.com/nonnoqteh/mirzabot-iran/actions) · [Operations and recovery](docs/operations.md) · [Security](SECURITY.md)

## Quick install

Use a fresh Ubuntu 24.04 or 26.04 server with systemd, curl and an interactive SSH terminal. We recommend 2 GB of RAM and 10 GB of free disk space. For testing, use a **separate bot and subdomain**. Reusing an active webhook URL can interrupt the live bot.

1. Point the domain's A record at this server. Remove any stale AAAA record. Use DNS only, with no CDN in front of Caddy.
2. Allow inbound TCP ports 80 and 443 and make sure both are free. Keep your SSH port unchanged.
3. Review [install.sh](install.sh) and [manage.py](manage.py). The command runs code from the main branch as root. In an SSH session as root, run

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/install.sh | bash
```

For a sudo account, replace the last part with `| sudo bash`.

| Prompt | What to enter |
|---|---|
| Bot domain | A hostname such as `bot.example.org`, without a scheme or path |
| Telegram admin ID | Your numeric Telegram user ID |
| BotFather token | The token from [BotFather](https://t.me/BotFather). Input is hidden. |
| Enable the web panel? | Press Enter for Telegram only. Enter `y` for web access and choose a password at the next password prompt. |
| VLESS XHTTP REALITY link | Paste your private link at the hidden prompt or press Enter for direct access. |

At the **Admin password** prompt, press Enter to generate a random 24-character password. The installer shows it once in the terminal after saving it. Store it in your password manager and keep it out of screenshots and session recordings. To choose your own password, enter 14-72 bytes and repeat it. You can retry without rebuilding. To reset an existing password, run `python3 /opt/mirzabot-iran/manage.py password` as root. Updating the installer alone leaves your password unchanged.

The installer checks dependencies, builds the containers, requests a TLS certificate, tests webhook access controls, verifies a database backup, enables scheduled jobs and registers the webhook. A different existing webhook URL stops registration.

When setup finishes, send `/start` to the bot and then `/panel` from the admin account. If enabled, the web panel is at `https://YOUR_DOMAIN/panel/login.php`. The initial username is `admin`.

**If quick setup succeeds, skip manual setup.** If a download or certificate request fails, fix the network or DNS and repeat the command. The installer reuses saved settings and the existing checkout. It does not update the code.

## Docker Hub access

Quick setup checks the local Docker cache before pulling missing Composer, PHP, MariaDB and Caddy images. If a Docker Hub pull fails, for example with HTTP 403, setup asks whether you trust `docker.arvancloud.ir`. Press Enter to stop without switching, or enter `y` to try the mirror. Only this project changes, and only after all four images are available. Xray still uses GHCR. A mirror can serve different image contents. Use only a registry you trust.

If you started quick setup with an older checkout and stopped during the image build, update the clean checkout with `cd /opt/mirzabot-iran && git pull --ff-only`. Check that your saved domain and bot are dedicated to this installation before running `bash install.sh`. Continuing quick setup can register a webhook.

## Network requirements

The server needs access to GitHub, Ubuntu and Debian package repositories, Docker Hub (or a trusted mirror) and Composer. Xray also requires GHCR. The optional proxy covers the main Telegram API function. Downloads, panel requests and incoming Telegram updates use separate connections.

```mermaid
flowchart TD
    T["Telegram"] -->|"HTTPS POST"| C["Caddy"]
    C -->|"hook.php"| W["Apache and PHP"]
    W --> D["Private MariaDB"]
    W -->|"Optional"| X["Local Xray"]
    X --> A["Telegram Bot API"]
    W -->|"Direct"| A
```

## Manual setup

Choose this path from the start for an [existing Docker Caddy](docs/existing-caddy.md) or a trusted Docker Hub mirror. Host Nginx or Apache requires custom routing. Keep the existing services running.

Connect with `ssh -p 22 USER@SERVER_IP`, adjusting the port and user. Run the following on the server.

```bash
sudo -i
apt-get update
apt-get install -y git curl python3 ca-certificates gzip
docker version
docker compose version
ss -lntp | grep -E ':(80|443) ' || true
docker ps --format 'table {{.Names}}\t{{.Networks}}\t{{.Ports}}'
```

Install [Docker and Compose](https://docs.docker.com/engine/install/ubuntu/) if needed. Compose must support `up --wait`.

```bash
git clone https://github.com/nonnoqteh/mirzabot-iran.git /opt/mirzabot-iran
cd /opt/mirzabot-iran
python3 manage.py install
```

For ZIP installs, extract the files so that `manage.py` is directly under `/opt/mirzabot-iran`. Keep the checkout owned by root.

Manual mode adds two choices. For existing Docker Caddy, enter `y`, the shared bridge network and the Caddy container name. Add the generated site block and reload Caddy before publishing. Otherwise press Enter for standalone Caddy. For the registry, press Enter for `docker.io` or enter a trusted mirror hostname. To resume an interrupted build after configuration, run `python3 manage.py up`.

### Verify and activate

Run each command only after the previous one succeeds.

```bash
cd /opt/mirzabot-iran
python3 manage.py verify
python3 manage.py timers
python3 manage.py publish
python3 manage.py status
```

- `verify` restores a fresh SQL backup in a temporary database and removes that database afterwards.
- `timers` runs scheduled jobs every minute and backs up SQL at 04:15 Tehran time. The newest seven snapshots are retained.
- `publish` checks that unauthenticated requests are rejected and registers `https://YOUR_DOMAIN/hook.php` with a secret token. Use `python3 manage.py publish --replace-webhook` only for an intentional migration. It redirects future updates.
- Test delivery with `/start` and `/panel` in Telegram. Automated checks cannot verify your network or live bot.

## Scope and source

This project provides an English installer and documentation. The upstream bot and web panel retain their own language settings. Configure products, pricing and sales panels in MirzaBot. Only the webhook, Caddy health check and optional web panel are exposed. Payment callbacks, invoice short links and other public routes require separate integration. Use the original subscription URL from your panel.

The build fetches the commit in [UPSTREAM](UPSTREAM). The [build overlay](runtime/prepare.py) loads private settings outside the web root, configures optional proxy support, TLS checks, secure sessions, writable queue paths and scheduled jobs. Automatic Telegram backup uploads are disabled. Keep encrypted off-server backups of SQL, private settings and storage.

Distributed under AGPL-3.0-or-later. Preserve the upstream [LICENSE](LICENSE), [NOTICE](NOTICE) and author links. Make the corresponding source and modifications available to users of your installation. Keep runtime secrets out of Git.

## Server manager

New quick installs register the `mirza` command. On an existing root-owned installation, first review the changes on GitHub, then run as root.

```bash
cd /opt/mirzabot-iran && git pull --ff-only && python3 -I manage.py link && mirza
```

If another program already owns that command, use `python3 -I /opt/mirzabot-iran/manage.py menu`. Opening the menu leaves your bot and webhook unchanged. On a working deployment, skip **Install or resume**. Choose **Status** to check the bot, or **Check upstream version** to compare commits.

| Command | Behavior |
|---|---|
| `mirza check` | Compare the installed MirzaBot reference with upstream main. |
| `mirza update` | Review the commit and type UPDATE to build and migrate. |
| `mirza self-update` | Fetch installer changes and show the diff summary. Type INSTALLER to fast-forward a clean main branch. Reopen the menu afterwards. |
| `mirza backup` / `mirza verify` | Create an SQL backup or test a fresh backup in a temporary database. |
| `mirza restore` | Select a pre-update snapshot, then type RESTORE to replace the active bot image, SQL and storage with a restored copy. Current connection settings stay in place. |
| `mirza recover` | After an interrupted migration, type RECOVER to reconnect the previous volumes and image. |
| `mirza proxy` | Replace an existing XHTTP link. The previous configuration is reapplied if the identity check fails. |
| `mirza status` / `mirza logs` | Check health or read recent private container logs. |
| `mirza restart` / `mirza password` | Restart the stack with confirmation or change the web admin password. |

### Before updating

Automatic application migration supports **standalone Caddy only**. Use a maintenance window. Keep encrypted off-host backups and enough space for another image, a second database, storage and compressed snapshots. The candidate is the current upstream main commit, which may be unreleased. Review it before allowing new code to access credentials. No update runs on a timer.

The installer builds the candidate and checks the overlay, PHP syntax and Apache configuration before stopping services. During migration, scheduled bot jobs pause. The manager preserves the old image and volumes, copies private settings and archives SQL and storage under `/var/lib/mirza-ir/snapshots/`. It restores into fresh volumes, runs schema setup and checks Telegram identity before reopening Caddy. A failed migration or HTTPS check triggers a rollback attempt. If interrupted, inspect the state before running `mirza recover`. An outage or rollback can affect messages or writes made during that window. Test /start and /panel after every update.

Snapshots include secrets. They are separate from rotating SQL backups. Local restore requires the retained Docker image and matching bot, domain and admin. It can revert panel passwords, webhook secrets and transaction data. Review those settings before resuming sales. Keep prior volumes, images and snapshots until you have verified the new deployment. They consume disk space and are not pruned automatically. Do not use Docker volume pruning or `down -v`. See [operations](docs/operations.md) for standalone SQL recovery.
