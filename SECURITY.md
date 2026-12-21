# Security

Use GitHub private vulnerability reporting when available. Otherwise request a private contact channel. Never publish tokens, VLESS links, passwords, session cookies, backups or private logs. Replace exposed credentials. The connector displays the link during input and replacement.

Prefer a dedicated host and trusted infrastructure. On a shared host, review the [3X-UI host checks](README.md#sharing-a-server-with-3x-ui) before proceeding. The read-only host check does not isolate applications or protect the panel from system-wide changes by the upstream installer. Review the helper and [original MirzaBot installer](https://github.com/mahdiMGF2/mirzabot) before running as root. The upstream script can update itself and manage packages, web services, databases and firewall settings. Its printed SHA-256 identifies the initial download only. The connector checks Xray against the digest published with the same release. Review upstream changes before updating.

## Host changes

- The checkout lives under `/opt/mirza-connect`. Keep it root-owned. Keep `/etc/mirza-connect` private. It contains the saved link and a hosts snapshot. Xray runs as a dynamic systemd user with a systemd credential.
- A tagged hosts entry maps `api.telegram.org` to `127.77.0.1`. The nftables table `ip mirza_connect` directs local TCP 443 traffic for that IP to a loopback Xray tunnel on port 19081. The tunnel forwards TLS without installing a certificate.
- The route affects all host applications using system DNS for this hostname. Containers, custom DNS and hardcoded addresses may bypass it. Incoming webhooks, GitHub and package downloads need independent connectivity.
- The units are `mirza-connect-xray.service` and `mirza-connect-route.service`. Run `mirza-connect status` after firewall or DNS changes. Never flush the entire firewall to troubleshoot this route.
- Before uninstalling, save anything you need outside the checkout, including local Git branches and the original link. Removing the tunnel may interrupt Telegram access. Shared packages and system logs remain.

## Combined installation

- The combined installer checks the SHA-256 digests of the connector launcher and the upstream 3X-UI installer. The connector checkout, bot installer and panel release are resolved at installation time.
- 3X-UI uses SQLite, a random admin password and a separate Certbot certificate. Keep both DNS records active. The deploy hook at `/etc/letsencrypt/renewal-hooks/deploy/mirza-xui` restarts an active panel when its certificate renews.
- Protect `/root/mirza-duo/panel.log` and `/etc/x-ui/install-result.env`. Use the final HTTPS URL printed after verification. If certificate configuration fails, leave the systemd startup gate in place until TLS settings have been checked.
