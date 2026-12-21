# MirzaBot Iran

Prepare a Telegram connection on a fresh Ubuntu server, then run [the original MirzaBot installer](https://github.com/mahdiMGF2/mirzabot). This independent project provides the connection helper. MirzaBot manages its own app, database, web server, webhook, backups and updates.

**Already using our Docker edition?** Keep your running deployment and use the [Docker guide](DOCKER.md). The native installer is for a separate, clean server. It does not import Docker users, subscription records, payments or settings.

## Quick start

Use a fresh Ubuntu 24.04 or 26.04 server with systemd, curl, an interactive root SSH session, and free ports 80 and 443. Point a dedicated domain at the server. Use a separate test bot when evaluating a second installation. The same bot can only deliver updates to one webhook at a time.

Review [official.sh](official.sh), [connect.py](connect.py), the [link parser](runtime/proxy.py) and the [upstream script](https://github.com/mahdiMGF2/mirzabot/blob/main/install.sh) before running code as root. The command downloads the current main branch.

```bash
curl -fsSL https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/main/official.sh | bash
```

1. Paste your private VLESS XHTTP REALITY link at the hidden prompt. Press Enter for direct access if the server already reaches Telegram.
2. For a tunnel, read the host-wide routing notice and type `ENABLE`. The connector checks the Xray download and tests Telegram over HTTPS. Direct mode skips the service and routing changes.
3. Type `INSTALL` to hand control to the upstream installer. Choose its install option and follow its prompts. Enter your bot token and admin ID only in the upstream installer.
4. Send `/start` and `/panel` in Telegram. Check delivery again after a reboot or update.

The upstream shell script can update itself and install packages or change Apache, database, DNS and firewall settings. The helper prints a SHA-256 digest of the first download for identification. The project does not pin or audit subsequent upstream downloads. You must trust both projects and your proxy operator.

## Update and manage

Use `mirza` for the upstream menu, including bot updates. The helper does not patch PHP, replace the upstream command or edit the bot database. The native installation uses upstream backup and recovery procedures. Back up before updating. Future changes to routing, DNS, Telegram endpoints or the upstream installer can still affect compatibility.

| Command | Purpose |
|---|---|
| `mirza` | Open the original MirzaBot menu after installation. |
| `mirza-connect status` | Test the local tunnel and the host route to Telegram. |
| `mirza-connect change` | Replace a link privately, or reactivate a disabled connection. A failed test attempts to restore the previous link. |
| `mirza-connect official` | Start the original installer if you stopped after the connection test. |
| `mirza-connect disable` | Remove the managed hosts entry and nftables table and stop both services. Private files stay on disk. |

The `mirza-connect` command is installed only in tunnel mode. If you enter a bad link after setup created the helper, run `mirza-connect change` and then `mirza-connect official`. After the original installer has created its own command, use `mirza` to resume. Direct mode requires no connector command.

## What changes on the server

- The helper checkout lives under `/opt/mirza-connect`. Xray runs as a dynamic systemd user with a private credential from `/etc/mirza-connect/link.json`. Keep that directory private. The binary is downloaded from [XTLS/Xray-core v26.11.9](https://github.com/XTLS/Xray-core/releases/tag/v26.11.9) for amd64 or arm64 and checked against the SHA-256 published alongside it. Updating MirzaBot does not update Xray.
- A tagged line maps `api.telegram.org` to `127.77.0.1` in `/etc/hosts`. The dedicated nftables table `ip mirza_connect` forwards local TCP connections for that IP on port 443 to a loopback-only Xray tunnel on port 19081. The tunnel forwards TLS to Telegram without installing a certificate or decrypting traffic. Apache can still listen on port 443.
- This affects **all applications on the host** using the system resolver for that hostname. Containers, external DNS clients, custom proxies and hardcoded addresses may bypass it. It does not route GitHub, package downloads, certificate requests, incoming webhooks or panel traffic. Those need independent connectivity.
- The systemd units are `mirza-connect-xray.service` and `mirza-connect-route.service`. A firewall reload or cloud-init rewrite of hosts can remove the route. Run `mirza-connect status` after such changes. If missing, inspect the conflict before using `mirza-connect change`. Do not flush the system firewall.
- A successful HTTPS probe checks outbound connectivity only. If the bot fails to reply, check public DNS, certificates, inbound HTTPS and webhook status with the official tools.

## Project links

[Automated checks](https://github.com/nonnoqteh/mirzabot-iran/actions) · [Security](SECURITY.md) · [Docker edition](DOCKER.md) · [License](LICENSE) · [Notice](NOTICE)

Keep credentials, personal configuration and backups out of public issues and Git. Preserve upstream attribution and provide corresponding source when distributing modified versions.
