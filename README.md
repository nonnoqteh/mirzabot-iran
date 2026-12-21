# MirzaBot Iran

[![Installer checks](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml/badge.svg)](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml)

Set up Telegram connectivity on an Ubuntu server in Iran and continue with the [original MirzaBot installer](https://github.com/mahdiMGF2/mirzabot). This independent helper checks PHP availability and optionally sets up Xray. MirzaBot handles the domain, bot token, administrator, database, webhook and application updates.

**Recommended for new installations: Ubuntu 24.04 LTS.** The native flow was tested on Ubuntu 24.04.4 amd64 with Mirza Pro 0.9.5 and PHP 8.5.13. The test covered Telegram connectivity, installation and bot replies. Future versions depend on upstream package availability.

[Install](#quick-start) · [Commands](#update-and-manage) · [Troubleshooting](#troubleshooting) · [Security](SECURITY.md) · [Docker edition](DOCKER.md)

## Quick start

Use a **fresh, dedicated server** with systemd, curl and an interactive root SSH session. Point a dedicated domain at the server, allow inbound TCP ports 80 and 443 and keep both ports free. The server needs direct access to GitHub and package repositories. Use a separate bot and hostname for testing to avoid moving a live webhook.

| Environment | Native installation |
|---|---|
| Ubuntu 24.04 LTS amd64 | Recommended and tested |
| Ubuntu 26.04 LTS | Conditional. Our test found PHP 8.5.4 and no compatible PPA packages. The installer checks again at runtime. |
| Ubuntu arm64 | Supported by the helper, pending an end-to-end installation test |
| Existing Docker installation | Keep using the [Docker edition](DOCKER.md). Native setup does not migrate your data. |

Review [official.sh](official.sh), [connect.py](connect.py), the [link parser](runtime/proxy.py) and the [upstream script](https://github.com/mahdiMGF2/mirzabot/blob/main/install.sh) before running code as root. The command downloads the current main branch.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash
```

1. **Check prerequisites.** Before requesting a link or changing routing, the helper checks local APT metadata and, if needed, the Ondrej PHP PPA for the current Ubuntu release and CPU. It looks for PHP 8.5.12+ or 8.4.27+ with matching CLI and Apache packages. The check reads metadata only. The upstream installer performs the actual package installation.
2. **Choose a connection.** Paste your VLESS XHTTP REALITY link. **The link is visible as you type or paste it**, including during `mirza-connect change`. Keep terminal scrollback, screenshots and recordings private. Press Enter for direct access if the server already reaches Telegram.
3. **Enable the tunnel.** In tunnel mode, read the host-wide routing notice and press Enter to confirm or type `n` to cancel. The helper checks the Xray download and tests Telegram over HTTPS. Direct mode skips the services and routing changes.
4. **Start MirzaBot.** Press Enter to launch the official installer or type `n` to cancel. Choose the install option in the upstream menu. Enter your domain, bot token and admin ID only in that installer.
5. **Verify delivery.** Send `/start` and then `/panel` from the admin account in Telegram. Configure your shop, products, prices and sales panels in MirzaBot from Telegram. The connector never configures the shop.

The upstream shell script can update itself and change packages, Apache, database, DNS and firewall settings. The helper prints a SHA-256 digest of the first download for identification. The project does not pin or audit subsequent upstream downloads. You must trust both projects and your proxy operator.

## Update and manage

Use `mirza` for the upstream menu, including bot updates. The helper does not patch PHP, replace the upstream command or edit the bot database. The native installation uses upstream backup and recovery procedures. Back up before updating. Future changes to routing, DNS, Telegram endpoints or the upstream installer can still affect compatibility.

| Command | Purpose |
|---|---|
| `mirza` | Open the original MirzaBot menu after installation. |
| `mirza-connect check` | Check PHP availability without changing the server. |
| `mirza-connect status` | Test the local tunnel and the host route to Telegram. |
| `mirza-connect change` | Replace a link privately, or reactivate a disabled connection. A failed test attempts to restore the previous link. |
| `mirza-connect official` | Start the original installer if you stopped after the connection test. |
| `mirza-connect disable` | Remove the managed hosts entry and nftables table and stop both services. Private files stay on disk. |

The `mirza-connect` command is installed only in tunnel mode. If you enter a bad link after setup created the helper, run `mirza-connect change` and then `mirza-connect official`. After the original installer has created its own command, use `mirza` to resume. Direct mode requires no connector command.

## Troubleshooting

| Symptom | Next step |
|---|---|
| No compatible PHP package set | Check `apt-cache policy php8.5 php8.4`. Prefer Ubuntu 24.04 on a fresh host or use the [Docker guide](DOCKER.md). Do not mix Ubuntu release repositories. |
| Could not read the PHP index | Check DNS and outbound HTTPS to `ppa.launchpadcontent.net`. Retry after fixing connectivity. This message does not establish that PHP is unavailable. |
| Installation stopped before the link prompt | After resolving the issue, rerun the quick start command. To repeat only the PHP check from the downloaded checkout, run `python3 -I /opt/mirza-connect/connect.py check`. |
| Existing connector detected | Run `mirza-connect status`. If the link failed, run `mirza-connect change`. Start the upstream installer with `mirza-connect official` only if upstream setup has not started yet. |
| Upstream installer detected | Run `mirza` to resume. Keep your existing files and database. |
| Xray startup failure | Run `journalctl -u mirza-connect-xray -n 25 --no-pager`. On older installs with `203/EXEC`, inspect `namei -l /usr/local/lib/mirza-connect/xray`. If the binary directory is 700, use `chmod 0755 /usr/local/lib/mirza-connect` and retry `mirza-connect change`. Keep the credential directory private. |
| HTTPS checks pass but the bot is silent | Check the domain, TLS certificate, incoming TCP 443, webhook errors and pending updates in `mirza`. Test with a real Telegram message. |

To update an existing connector, review incoming changes first, then run `cd /opt/mirza-connect && git pull --ff-only` as root on a clean checkout. This refreshes the helper code. It does not update the running Xray binary or restart MirzaBot.

## What changes on the server

- The helper checkout lives under `/opt/mirza-connect`. Xray runs as a dynamic systemd user with a private credential from `/etc/mirza-connect/link.json`. Keep that directory private. The binary is downloaded from [XTLS/Xray-core v26.11.9](https://github.com/XTLS/Xray-core/releases/tag/v26.11.9) for amd64 or arm64 and checked against the SHA-256 published alongside it. Updating MirzaBot does not update Xray.
- A tagged line maps `api.telegram.org` to `127.77.0.1` in `/etc/hosts`. The dedicated nftables table `ip mirza_connect` forwards local TCP connections for that IP on port 443 to a loopback-only Xray tunnel on port 19081. The tunnel forwards TLS to Telegram without installing a certificate or decrypting traffic. Apache can still listen on port 443.
- This affects **all applications on the host** using the system resolver for that hostname. Containers, external DNS clients, custom proxies and hardcoded addresses may bypass it. It does not route GitHub, package downloads, certificate requests, incoming webhooks or panel traffic. Those need independent connectivity.
- The systemd units are `mirza-connect-xray.service` and `mirza-connect-route.service`. A firewall reload or cloud-init rewrite of hosts can remove the route. Run `mirza-connect status` after such changes. If missing, inspect the conflict before using `mirza-connect change`. Do not flush the system firewall.
- A successful HTTPS probe checks outbound connectivity only. If the bot fails to reply, check public DNS, certificates, inbound HTTPS and webhook status with the official tools.

## Project links

[Automated checks](https://github.com/nonnoqteh/mirzabot-iran/actions) · [Security](SECURITY.md) · [Docker edition](DOCKER.md) · [License](LICENSE) · [Notice](NOTICE)

Keep credentials, personal configuration and backups out of public issues and Git. Preserve upstream attribution and provide corresponding source when distributing modified versions.
