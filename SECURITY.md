# Security reports

Use GitHub private vulnerability reporting under Security when available. Otherwise request a private contact channel without posting sensitive details.

Keep bot tokens, VLESS links, passwords, subscription IDs, user data, session cookies and backups out of issues, screenshots and commits. Revoke exposed credentials at the issuing service and update the installation. Never commit the state directory.

Use only infrastructure you are authorized to manage. The web panel is optional. Restrict payment and sales panel access separately. The proxy listens on container loopback. Use trusted configurations and registries. The Docker edition application commit is pinned, but image tags can change. Test and pin image digests for sensitive deployments.

This installer is independent of the upstream MirzaBot developers.

The native path runs the upstream installer as root and trusts upstream self-updates. Only use it on a fresh, dedicated host. Its optional Xray tunnel affects Telegram API traffic for the entire host. Inspect both projects before enabling it. Check the actual route after firewall, DNS and system updates. Keep /etc/mirza-connect private.
