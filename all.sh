#!/usr/bin/env bash
# Fresh hosts only. Keep installer input attached to SSH even under curl | bash.
panel_check() {
    local path ports
    for path in /etc/x-ui /usr/local/x-ui /usr/bin/x-ui /etc/default/x-ui \
        /etc/systemd/system/x-ui.service.d /etc/letsencrypt/renewal-hooks/deploy/mirza-xui; do
        [[ ! -e $path && ! -L $path ]] || { echo "Existing panel files: $path"; return 1; }
    done
    if systemctl cat x-ui.service >/dev/null 2>&1; then echo 'Existing x-ui service.'; return 1; fi
    ports=$(ss -H -lnt 'sport = :2096') || return 1
    [[ -z $ports ]] || { echo 'Free TCP 2096 before installation.'; return 1; }
    [[ ! -S /var/run/docker.sock ]] || { echo 'Use a fresh host without Docker.'; return 1; }
}

download() {
    curl -q -fsSL --proto '=https' --proto-redir '=https' --retry 2 --max-time 90 "$1" -o "$2"
    printf '%s  %s\n' "$3" "$2" | sha256sum -c -
    bash -n "$2"
}

valid_hostname() {
    local label
    local -a labels
    [[ ${#1} -le 253 && $1 =~ ^([a-zA-Z0-9-]+\.)+[a-zA-Z]{2,63}$ ]] || return 1
    IFS=. read -ra labels <<< "$1"
    for label in "${labels[@]}"; do
        [[ ${#label} -le 63 && $label != -* && $label != *- ]] || return 1
    done
}

panel_domain() {
    local bot=${1,,} name
    while true; do
        read -r -p '3X-UI hostname (e.g. panel-sanaei.example.com): ' name || return 1
        name=${name,,}
        if ! valid_hostname "$name"; then
            echo 'Enter a DNS hostname without a scheme, port or path.' >&2
        elif [[ $name == "$bot" ]]; then
            echo 'Choose a different hostname from MirzaBot.' >&2
        elif ! timeout 10s getent ahosts "$name" >/dev/null; then
            echo 'DNS lookup failed. Point the panel hostname at this server and retry.' >&2
        else
            printf '%s\n' "$name"
            return 0
        fi
    done
}

panel_port() {
    local port busy
    while true; do
        read -r -p '3X-UI HTTPS port [8443]: ' port || return 1
        port=${port:-8443}
        if [[ ! $port =~ ^[1-9][0-9]{0,4}$ ]] || (( port > 65535 )); then
            echo 'Enter a port from 1 to 65535 without leading zeros.' >&2
            continue
        fi
        case $port in
            22|80|443|2096|3306|19081)
                echo "TCP $port is reserved. Choose another port." >&2
                continue ;;
        esac
        busy=$(ss -H -lnt "sport = :$port") || return 1
        if [[ -n $busy ]]; then
            echo "TCP $port is in use. Choose another port." >&2
            continue
        fi
        printf '%s\n' "$port"
        return 0
    done
}

panel_certificate() {
    local bot=${1,,} name=${2,,}
    valid_hostname "$name" && [[ $name != "$bot" ]] || return 1
    echo "Requesting a separate HTTPS certificate for $name..."
    if ! certbot plugins --authenticators | grep -E '^\* apache([[:space:]]|$)' >/dev/null; then
        apt-get --no-remove install -y python3-certbot-apache
    fi
    certbot certonly --apache --non-interactive --keep-until-expiring \
        --cert-name "$name" -d "$name"
    systemctl enable --now certbot.timer
}

bot_domain() {
    local name
    name=$(awk -F"'" '/^\$domainhosts[[:space:]]*=/ {print $2}' "$1" | cut -d/ -f1) || return 1
    valid_hostname "$name" || return 1
    printf '%s\n' "$name"
}

install_panel() {
    local domain=$1 port=$2 live=/etc/letsencrypt/live/$1 unit=/etc/systemd/system/x-ui.service.d
    local bin=/usr/local/x-ui/x-ui result=/etc/x-ui/install-result.env certs base
    local hook=/etc/letsencrypt/renewal-hooks/deploy/mirza-xui
    [[ -s $live/fullchain.pem && -s $live/privkey.pem ]]
    # The upstream installer starts the unit itself. Defer startup until TLS is configured.
    mkdir -m 755 "$unit"
    printf '[Unit]\nConditionPathExists=/etc/x-ui/.mirza-tls-ready\n' > "$unit/00-mirza-gate.conf"
    systemctl daemon-reload
    echo 'Installing 3X-UI. Private output is saved under /root/mirza-duo.'
    env -i PATH="$PATH" HOME=/root LANG=C.UTF-8 TERM=dumb XUI_NONINTERACTIVE=1 \
        XUI_DB_TYPE=sqlite XUI_PANEL_PORT="$port" XUI_SSL_MODE=none \
        XUI_PASSWORD="$(openssl rand -hex 16)" bash "$work/sanaei.sh" \
        </dev/null > "$state/panel.log" 2>&1
    [[ -s $result && -x $bin ]]
    base=$(sed -n 's/^XUI_WEB_BASE_PATH=//p' "$result")
    [[ $base =~ ^[A-Za-z0-9_-]+$ ]]
    "$bin" cert -webCert "$live/fullchain.pem" -webCertKey "$live/privkey.pem"
    certs=$("$bin" setting -getCert)
    grep -Fxq "cert: $live/fullchain.pem" <<<"$certs"
    grep -Fxq "key: $live/privkey.pem" <<<"$certs"
    sed -i "s|^XUI_ACCESS_URL=.*|XUI_ACCESS_URL=https://$domain:$port/$base/|" "$result"
    mkdir -p "${hook%/*}"
    printf '%s\n' '#!/bin/sh' "[ \"\$RENEWED_LINEAGE\" = \"$live\" ] || exit 0" \
        'systemctl try-restart x-ui.service' > "$hook"
    chmod 755 "$hook"
    # Keep the panel stopped if the installed release changed the expected port or path.
    "$bin" setting -show | grep -Fx "port: $port"
    rm "$unit/00-mirza-gate.conf"
    systemctl daemon-reload
    systemctl enable x-ui.service
    systemctl start x-ui.service
    curl -q -fsS --noproxy '*' --resolve "$domain:$port:127.0.0.1" --retry 6 --retry-connrefused \
        --retry-delay 2 --max-time 10 "https://$domain:$port/$base/" -o /dev/null
    systemctl is-active --quiet x-ui.service
    echo "3X-UI HTTPS ready: https://$domain:$port/$base/"
    grep -E '^XUI_(USERNAME|PASSWORD)=' "$result"
    echo "Store these credentials privately. Restrict TCP $port to trusted admin IPs."
    echo 'Manage with x-ui and mirza. Configure inbounds and store settings separately.'
}

prepare_finish() {
    local state=$1 answer
    if [[ -e $state || -L $state ]]; then
        [[ -d $state && ! -L $state && $(stat -c '%u:%a' "$state") == 0:700 ]] ||
            { echo "Unsafe setup directory. Expected a root-owned directory with mode 700 at $state." >&2; return 1; }
        return 0
    fi
    [[ -d /root/confmirza && -x /usr/local/bin/mirza ]] ||
        { echo 'No native MirzaBot installation detected. Finish MirzaBot first.' >&2; return 1; }
    echo 'Existing MirzaBot detected. Only the official 3X-UI installer and panel TLS setup will run.'
    echo 'Back up this host first. Setup can install packages and reload Apache through Certbot.'
    read -r -p 'Add 3X-UI to this server? [Y/n] ' answer || return 1
    case ${answer,,} in
        ''|y|yes) mkdir -m 700 "$state" ;;
        *) echo 'Cancelled. No panel changes made.'; return 1 ;;
    esac
}

duo() (
    set -Eeuo pipefail
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin LC_ALL=C.UTF-8
    exec </dev/tty
    . /etc/os-release
    [[ $EUID == 0 && $ID == ubuntu && $VERSION_ID == 24.04 && -d /run/systemd/system ]] ||
        { echo 'Use a fresh Ubuntu 24.04 LTS server as root.'; exit 1; }
    cd /root
    umask 022
    exec 8>/run/mirza-duo.lock
    flock -n 8 || { echo 'Another combined installation is running.'; exit 1; }
    state=/root/mirza-duo
    config=/var/www/html/mirzaprobotconfig/config.php
    panel_check
    if [[ $# == 0 ]]; then
        busy=$(ss -H -lnt "sport = :19081")
        [[ -z $busy ]] || { echo "TCP 19081 is occupied."; exit 1; }
    fi
    work=$(mktemp -d /root/.mirza-duo-XXXXXXXX)
    trap 'rm -rf -- "$work"' EXIT
    download https://raw.githubusercontent.com/MHSanaei/3x-ui/4cae3d3a131930299715ed1e3844019c47c5994a/install.sh \
        "$work/sanaei.sh" aee5cb07650f8bdd061243966ecb423386e09d39434051d94e76f1a54ee237d3
    case "$*" in
        '')
            [[ ! -e $state && ! -e /opt/mirza-connect && ! -e /usr/local/bin/mirza-connect ]] ||
                { echo 'If MirzaBot is installed, run all.sh with --finish to add 3X-UI.'; exit 1; }
            download https://raw.githubusercontent.com/nonnoqteh/mirzabot-iran/8836b7fa46219d573c9531f8614e20736af52acf/official.sh \
                "$work/official.sh" 83c9d91da3a6a91b6a511165ee8b77d2693b84e1300c6bfdd0707be517db8ef9
            bash "$work/official.sh" --check-host
            echo 'Install Mirza Connect, MirzaBot and 3X-UI as root. Use two DNS hostnames on this VPS. Panel HTTPS defaults to TCP 8443.'
            echo 'Both installers can change system packages and services. Credentials appear in this terminal.'
            read -r -p 'Continue? [Y/n] ' answer
            case ${answer,,} in ''|y|yes) ;; *) exit 1 ;; esac
            mkdir -m 700 "$state"
            echo 'Choose Install in Mirza. Exit its menu with 0 after setup to continue automatically.'
            bash "$work/official.sh"
            ;;
        --finish) echo "Checking existing MirzaBot before adding 3X-UI..." ;;
        *) echo 'Usage: bash all.sh [--finish]'; exit 2 ;;
    esac
    [[ -s $config ]] || { echo 'Finish Mirza first, then use --finish.'; exit 1; }
    systemctl is-active --quiet apache2.service || { echo 'Apache is inactive. Check MirzaBot before continuing.'; exit 1; }
    if command -v mirza-connect >/dev/null; then mirza-connect status; fi
    domain=$(bot_domain "$config") || { echo 'Could not read the bot domain.'; exit 1; }
    curl -q -sS --noproxy '*' --resolve "$domain:443:127.0.0.1" --max-time 15 "https://$domain/" -o /dev/null
    panel_check
    echo "MirzaBot hostname: $domain"
    if [[ ${1:-} == --finish ]]; then prepare_finish "$state"; fi
    panel=$(panel_domain "$domain") || exit 1
    port=$(panel_port) || exit 1
    echo "Panel endpoint: https://$panel:$port. Restrict this port to trusted admin IPs."
    trap 'echo "Certificate setup failed. Check panel DNS and public TCP 80, then retry with --finish." >&2' ERR
    panel_certificate "$domain" "$panel"
    trap 'echo "Panel setup stopped. Check /root/mirza-duo/panel.log privately. Do not reinstall Mirza." >&2' ERR
    install_panel "$panel" "$port"
)
duo "$@"
