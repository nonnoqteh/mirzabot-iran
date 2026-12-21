<div align="center">

# MirzaBot Iran

**Connect an Ubuntu server in Iran to Telegram and launch the original MirzaBot installer.**

[![Installer checks](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml/badge.svg)](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml)
[![Latest release](https://img.shields.io/github/v/release/nonnoqteh/mirzabot-iran?label=Release&color=238636)](https://github.com/nonnoqteh/mirzabot-iran/releases/latest)
[![Ubuntu 24.04 LTS](https://img.shields.io/badge/Ubuntu-24.04%20LTS-E95420?logo=ubuntu&logoColor=white)](#compatibility)

[Install both](#install-both) · [Quick start](#quick-start) · [3X-UI](#sharing-a-server-with-3x-ui) · [Commands](#commands) · [Troubleshooting](#troubleshooting) · [Support](#support) · [Security](SECURITY.md)

</div>

Mirza Connect checks network access and PHP availability. It then tests Telegram directly or through your own **VLESS XHTTP REALITY** tunnel. The [original MirzaBot installer](https://github.com/mahdiMGF2/mirzabot) handles your domain, BotFather token, admin ID, database, webhook and bot updates.

> [!WARNING]
> **Already running Docker?** Stay on [legacy-docker](https://github.com/nonnoqteh/mirzabot-iran/tree/legacy-docker). Pulling `main` or running `mirza self-update` can remove the Docker management files. Follow the [Docker instructions](#docker-installations).

## Install both

**New VPS only · Ubuntu 24.04 LTS · Experimental**

Install **MirzaBot + Sanaei 3X-UI + Telegram routing** from one interactive root SSH command. For MirzaBot alone, skip to [Quick start](#quick-start). For an existing panel, use the [host checklist](#sharing-a-server-with-3x-ui).

Point **two different DNS-only hostnames** at this VPS. For example, create A records for `bot.example.com` and `panel-sanaei.example.com` using the same server IP. Choose your own names. Allow public TCP 80 and 443. Restrict the chosen 3X-UI TCP port (default **8443**) to your admin IP in the provider firewall before starting. Keep 2096, 3306 and 19081 free. Use a private terminal. Review [all.sh](all.sh), [Mirza Connect](official.sh) and the [Sanaei installer](https://github.com/MHSanaei/3x-ui/blob/4cae3d3a131930299715ed1e3844019c47c5994a/install.sh). Both upstream installers run as root and can change system packages and services.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/all.sh | bash
```

1. Paste a working **VLESS XHTTP REALITY** link for Telegram. Input is visible. Press Enter without a link only if Telegram works directly. The optional route affects host applications using system DNS.
2. Choose **Install** in MirzaBot. Enter the bot hostname (for example `bot.example.com`), BotFather token and Telegram admin ID there. Once installation completes, exit the menu with **0** if it stays open.
3. At **3X-UI hostname**, enter a different hostname such as `panel-sanaei.example.com` without a scheme, port or path.
4. At **3X-UI HTTPS port [8443]**, press Enter for **8443** or type a free TCP port such as `9443`. Busy ports and ports reserved for SSH, web, subscriptions, MySQL and the connector are rejected. Certbot uses Apache to request a separate certificate. The installer sets up 3X-UI with SQLite and random credentials. With the default port the URL looks like `https://panel-sanaei.example.com:8443/<random-path>/`. Save the printed URL and credentials privately.
5. Open the panel from your admin network and test `/start` in Telegram. Create your own inbounds and configure the store in `/panel`. The supplied VLESS link provides outbound connectivity only. No products or sales accounts are created.

<details>
<summary>Recovery and updates</summary>

Use `mirza` and `x-ui` for their respective updates. Keep both DNS records pointed at the VPS. The Certbot timer checks for renewals. The panel deploy hook restarts 3X-UI only when its own certificate renews. The wrapper checks the downloads of both launcher scripts. The connector checkout, MirzaBot and the 3X-UI release are resolved at install time.

If interrupted after Mirza setup started, finish with `mirza` (or `mirza-connect change` then `mirza-connect official` for a failed tunnel). Once Apache and the bot certificate are ready, append `-s -- --finish` after `bash` in the command above. This also lets you retry panel certificate issuance after correcting DNS. It requires the original setup marker and stops if panel files already exist.

If 3X-UI setup itself failed, inspect `/root/mirza-duo/panel.log` privately. It can contain passwords and API tokens. The initial HTTP URL there is temporary. Use the final HTTPS URL in `/etc/x-ui/install-result.env` after success. A startup gate may remain if TLS setup failed. Inspect the certificate settings before starting the service. No automatic rollback of upstream changes is performed.

</details>

## Quick start

We recommend a dedicated **Ubuntu 24.04 LTS** server with systemd, curl and an interactive root SSH session. Point a dedicated domain at the server, keep TCP ports **80** and **443** free and reachable, and make sure the server can reach GitHub and package repositories directly.

Review [official.sh](official.sh), [connect.py](connect.py) and the [upstream installer](https://github.com/mahdiMGF2/mirzabot/blob/main/install.sh) before running this command as root. It uses the current `main` branch.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash
```

The installer checks local conflicts first. It then checks DNS and outbound HTTPS for GitHub and the original installer, then refreshes your configured APT repositories. If a check fails, setup stops before installing packages. Once Git and Python are ready, the helper checks PHP availability. Direct access to Telegram is optional.

<details>
<summary>Run only the network and repository checks</summary>

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash -s -- --check
```

This refreshes APT package lists as root without installing packages or changing DNS, mirrors or Telegram routing. It skips PHP and Telegram checks. If the initial download fails, the helper cannot run. Check access to `raw.githubusercontent.com` first.

</details>

1. **Choose a connection.** Paste your VLESS link or press <kbd>Enter</kbd> for direct access. The link is visible on screen. Keep screenshots and recordings private.
2. **Confirm setup.** In tunnel mode, read the host-wide routing notice and press <kbd>Enter</kbd> to enable it. Once Telegram responds over HTTPS, press <kbd>Enter</kbd> to launch MirzaBot. Type `n` at either confirmation to cancel.
3. **Finish in MirzaBot.** Choose **Install** and enter your domain, bot token and numeric admin ID. Send `/start` to your bot, then open `/panel` in Telegram to configure your store.

## Sharing a server with 3X-UI

> [!CAUTION]
> Shared hosting is experimental. The [upstream installer](https://github.com/mahdiMGF2/mirzabot/blob/main/install.sh) expects a fresh server. It can upgrade packages and change DNS, firewall, web and database settings. Use a separate VPS if downtime would affect customers.

**Before installing MirzaBot**, run this read-only inspection as root. It skips APT, package installation, service changes and Telegram routing.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash -s -- --check-host
```

| Result | What to do |
|---|---|
| `[BLOCK]` on TCP 80 or 443 | MirzaBot needs these ports for Apache and certificates. Check `ss -lntp` and Docker port mappings. A different domain alone cannot free a port. |
| `[BLOCK]` on TCP 3306 or existing software | Preserve the existing database and web server. Use a separate host. |
| `[WARN]` on TCP 19081 | Only tunnel mode needs `127.77.0.1:19081`. The connector checks the exact bind before setup. |
| 3X-UI detected | Review the checklist below. The normal installer asks for `y` to continue. Pressing Enter cancels at this prompt. |

1. Back up the panel database, certificates and server off-host. Verify that you can restore them and access the VPS console.
2. Check the panel, subscription service, all inbounds including disabled ones, and certificate renewal jobs. For example, a panel on TCP 8443 and subscriptions on 2096 can leave 80 and 443 free. Keep a separate hostname for the bot.
3. Review the [host-wide Telegram route](SECURITY.md#host-changes). It can affect the panel's own Telegram notifications. If you accept the risks, use the normal [quick start](#quick-start). The helper never edits panel accounts or moves inbounds.
4. After setup, test the panel, an existing client, subscription refresh, certificate renewal settings and a bot reply. Check `mirza-connect status` if using the tunnel.

Detection covers common x-ui paths, systemd, active IPv4/IPv6 TCP listeners and published ports on the default local Docker socket. Custom paths, stopped containers, rootless Docker, NAT rules and future port use can escape detection. A clean report cannot guarantee coexistence. On a server already running MirzaBot, its own ports will appear busy.

## Commands

Run these commands as root. **`mirza` manages the bot.** The helper installs **`mirza-connect`** only when you choose tunnel mode.

| Command | What it does |
|---|---|
| `mirza` | Open MirzaBot for updates, backups and recovery. |
| `mirza-connect status` | Test the tunnel and the host route to Telegram. |
| `mirza-connect change` | Replace the visible VLESS link or reactivate the tunnel. |
| `mirza-connect check` | Check whether compatible PHP packages are available. |
| `mirza-connect official` | Launch the upstream installer if you stopped after the connection check. Once installation has started, use `mirza`. |
| `mirza-connect update` | Review incoming changes and fast-forward a clean checkout to `main`. |
| `mirza-connect update-xray` | Verify and install the pinned Xray release. An active tunnel restarts and restores the previous binary if checks fail. |
| `mirza-connect disable` | Stop routing and keep the saved link. |
| `mirza-connect uninstall` | Type `REMOVE` to delete the connector, saved link and managed routing. MirzaBot and its database stay installed. |

Run `mirza-connect update` before `mirza-connect update-xray` to pick up a newer Xray version when available. MirzaBot updates run separately through `mirza`.

<details>
<summary>Upgrading a native connector installed before v1.0.0</summary>

Review the incoming changes first.

```bash
cd /opt/mirza-connect && git fetch origin main && git diff --stat HEAD FETCH_HEAD
```

On a clean `main` branch, run `git merge --ff-only FETCH_HEAD` from the same directory.

</details>

## Compatibility

| Environment | Status |
|---|---|
| Ubuntu 24.04 LTS · amd64 | ✅ Tested on 24.04.4 with Mirza Pro 0.9.5 and PHP 8.5.13. |
| Ubuntu 26.04 LTS | Depends on package availability. Our test found only PHP 8.5.4. |
| Ubuntu · arm64 | Full installation still needs testing. |

The helper looks for PHP 8.5.12+ or 8.4.27+ packages. MirzaBot installs PHP.

## Troubleshooting

| Symptom | Next step |
|---|---|
| DNS or HTTPS failed | Check the named host, system resolver, outbound TCP 443, system clock and CA certificates. |
| APT refresh failed | Run `apt-get update --error-on=any` as root. Check the reported mirror, signature or lock error before retrying. |
| PHP check failed | Check repository access and package versions. Run `python3 -I /opt/mirza-connect/connect.py check`, then retry the installer on a fresh host. |
| Tunnel unavailable | Review `journalctl -u mirza-connect-xray -n 25 --no-pager` privately. Retry with `mirza-connect change`. Check routing after firewall or DNS changes. |
| HTTPS works but the bot is silent | Check the inbound webhook separately. Verify DNS, TLS, port 443 and webhook errors in `mirza`. |

## Docker installations

Back up first. On an existing clean Docker checkout, review the [archived version](https://github.com/nonnoqteh/mirzabot-iran/blob/legacy-docker/DOCKER.md) and switch only if the checkout can fast-forward.

```bash
cd /opt/mirzabot-iran && test -z "$(git status --porcelain)" &&
git fetch origin legacy-docker && git merge-base --is-ancestor HEAD FETCH_HEAD &&
git switch -c legacy-docker FETCH_HEAD
```

Keep using the local Docker manager on that branch. The archived bootstrap and self-updater target main. Do not run them. No automatic migration is provided.

## Support

☕ If Mirza Connect saved you time, you can [buy me a coffee](https://github.com/nonnoqteh#-_-support---donate).

**USDT · BNB Smart Chain (BEP-20)**

```text
0x12a51C9cAe93D91Fb2b3a579aC8ED9d9EF50DE7C
```

**TRX · TRON**

```text
TW61xDG1JFohBzALGxK1EXUWnboi13S8f9
```

For **card-to-card transfers** or **Sheba (IBAN)**, see the [donation details on my GitHub profile](https://github.com/nonnoqteh#-_-support---donate).

---

Maintained by [Nawid Dadwar](https://github.com/nonnoqteh) · [Upstream MirzaBot](https://github.com/mahdiMGF2/mirzabot) · [License](LICENSE) · [Attribution](NOTICE)
