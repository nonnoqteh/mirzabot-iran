# Use an existing Docker Caddy

Back up the existing site's Caddyfile and Compose file privately. Use a separate domain. Caddy must see the real client IP.

## Share a bridge network

Give the manual installer your Caddy container name and an existing bridge network. To create a dedicated network, replace YOUR_CADDY_CONTAINER and run

```bash
docker network create mirza-edge
docker network connect mirza-edge YOUR_CADDY_CONTAINER
```

## Keep the network after container recreation

Add the external network to the existing site's Compose file. Preserve the current service name and all existing networks. This example shows only the relevant settings.

```yaml
services:
  edge:
    networks: [frontend, mirza-edge]
networks:
  frontend: {}
  mirza-edge:
    external: true
```

Run `docker compose config -q` in the existing site directory. The network connection above takes effect immediately. Schedule any recreation for a maintenance window. If the Caddy container name changes, update `/var/lib/mirza-ir/app/edge`.

## Add the site

After manual setup, print the generated Caddyfile with the first command below. Append its contents once as a separate site block to the active Caddyfile. Check for duplicate domains. Then validate and reload with the remaining commands.

```bash
cat /var/lib/mirza-ir/Caddyfile
docker exec YOUR_CADDY_CONTAINER caddy validate --config /etc/caddy/Caddyfile &&
docker exec YOUR_CADDY_CONTAINER caddy reload --config /etc/caddy/Caddyfile
```

For a single bind-mounted file, edit it in place so the container sees the changes. To roll back, remove the new site block or restore the original file, validate and reload.

Before publishing, check `https://YOUR_DOMAIN/healthz`. This checks Caddy only. After publishing, send `/start` to test delivery. If PHP is unreachable, check that both containers share a network and that the name `mirza-ir-web` is unique.
