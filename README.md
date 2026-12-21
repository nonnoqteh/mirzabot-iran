<div align="center">

# MirzaBot Iran

**Install MirzaBot and Sanaei 3X-UI on one fresh Ubuntu server.**

[![Installer checks](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml/badge.svg)](https://github.com/nonnoqteh/mirzabot-iran/actions/workflows/check.yml)
[![Ubuntu 24.04 LTS](https://img.shields.io/badge/Ubuntu-24.04%20LTS-E95420?logo=ubuntu&logoColor=white)](#install-both)

[Install both](#install-both) · [Add 3X-UI](#add-3x-ui) · [MirzaBot only](#mirzabot-only) · [Management](#management) · [Recovery](#recovery) · [Support](#support)

</div>

This independent project runs the official [MirzaBot](https://github.com/mahdiMGF2/mirzabot/blob/main/install.sh) and [3X-UI](https://github.com/MHSanaei/3x-ui/blob/4cae3d3a131930299715ed1e3844019c47c5994a/install.sh) installers. It checks for conflicts, tests Telegram access and sets up separate HTTPS certificates. Each project handles its own updates.

## Install both

> [!IMPORTANT]
> **Experimental.** Use a fresh Ubuntu 24.04 LTS VPS with systemd, curl and a private root SSH session. The combined installation still needs a full VPS test. For an existing server, see [host checks](#sharing-a-server-with-3x-ui).

Point two different DNS-only hostnames at the same server IP. Replace the examples with your own names.

| Service | Example hostname | TCP access |
|---|---|---|
| MirzaBot | `bot.example.com` | Public 80 and 443 |
| Sanaei 3X-UI | `panel-sanaei.example.com` | Restrict 8443 or your chosen port to your admin IP in the provider firewall |

Keep TCP 2096, 3306 and 19081 free. GitHub and package repositories must be reachable before the tunnel starts. Review [all.sh](all.sh) and the [host changes](SECURITY.md#host-changes) before running as root.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/all.sh | bash
```

1. **Telegram** — Paste a working VLESS XHTTP REALITY link, or press Enter for direct access. The link is visible. Tunnel mode affects all host applications using system DNS for `api.telegram.org`.
2. **MirzaBot** — Choose **Install** in the official menu. Enter the bot hostname, BotFather token and numeric admin ID there. If the menu stays open after installation, press **0** to continue.
3. **3X-UI** — Enter the panel hostname without a scheme, port or path. Press Enter for **8443** or type a free port such as `9443`. Save the final HTTPS URL and generated credentials privately.

Test `/start` in Telegram and sign in to 3X-UI. Create inbounds in the panel, then connect the panel and configure your store through `/panel` in Telegram. The VLESS link is only for outbound Telegram access.

## Add 3X-UI

Already installed MirzaBot using `official.sh`? Back up the server, point a second hostname to it and run this command on Ubuntu 24.04. It checks the native bot installation, Apache, bot HTTPS and any installed connector. It stops if panel files already exist.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/all.sh | bash -s -- --finish
```

Press Enter to confirm when prompted, then enter the panel hostname and port. MirzaBot and the tunnel are not reinstalled. You can also use this command to resume an interrupted combined setup before 3X-UI was installed.

## MirzaBot only

Use [official.sh](official.sh) for the Telegram connection and MirzaBot without installing 3X-UI.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash
```

### Sharing a server with 3X-UI

If you already run 3X-UI, **skip the combined installer**. This read-only check reports common conflicts before a MirzaBot-only installation.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash -s -- --check-host
```

Back up first. Check disabled inbounds, custom listeners and certificate renewal ports manually. MirzaBot may change packages, DNS, Apache, databases and firewall rules. Use a separate VPS if services conflict.

**Existing Docker users** should stay on [legacy-docker](https://github.com/nonnoqteh/mirzabot-iran/blob/legacy-docker/DOCKER.md). Switching to `main` or running the old self-updater can remove management files.

## Management

| Command | Purpose |
|---|---|
| `mirza` | Manage, back up or update MirzaBot |
| `x-ui` | Manage or update 3X-UI |
| `mirza-connect status` | Test Telegram routing in tunnel mode |
| `mirza-connect change` | Replace the VLESS link |
| `mirza-connect update` | Update the connector |
| `mirza-connect update-xray` | Update its Xray binary |

## Recovery

- **Telegram connection failed** — Run `mirza-connect change`, then `mirza-connect official` if the MirzaBot installer has not started. For an interrupted MirzaBot installation, run `mirza`.
- **Panel certificate failed** — Check both DNS records and public TCP 80. Once MirzaBot HTTPS works, retry [Add 3X-UI](#add-3x-ui).
- **Panel files already exist** — Check `/root/mirza-duo/panel.log` privately. It can contain passwords and API tokens. Verify TLS before starting the panel.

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
