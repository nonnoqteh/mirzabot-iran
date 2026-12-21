#!/usr/bin/env bash
# Fresh hosts only. Preserve the terminal for both interactive installers.
mirza_official() (
    set -Eeuo pipefail
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin LC_ALL=C.UTF-8 LANGUAGE=en
    exec </dev/tty
    [[ $EUID == 0 ]] || { echo 'Run as root.'; exit 1; }
    . /etc/os-release
    [[ $ID == ubuntu && ( $VERSION_ID == 24.04 || $VERSION_ID == 26.04 ) && -d /run/systemd/system ]] ||
        { echo 'Use a fresh Ubuntu 24.04 or 26.04 server with systemd.'; exit 1; }
    if [[ -e /var/lib/mirza-ir || -d /opt/mirzabot-iran ]]; then
        echo 'Docker edition detected. Keep using the Docker manager. No migration was attempted.'
        exit 1
    fi
    if [[ -x /usr/local/bin/mirza || -f /root/install.sh ]]; then
        echo 'Upstream installer detected. Use mirza to resume or manage the installation.'
        exit 1
    fi
    if [[ -x /usr/local/bin/mirza-connect ]]; then
        echo 'Connector already installed. Check mirza-connect status, then use mirza-connect official.'
        echo 'Use mirza-connect change if you need to replace a failed link.'
        exit 1
    fi
    for path in /root/install.sh /root/confmirza /usr/local/bin/mirza /var/www/html/mirzaprobotconfig /var/lib/mysql; do
        if [[ -e $path || -L $path ]]; then
            echo "Existing installation or database found at $path. Stopping without changes."
            exit 1
        fi
    done
    if awk '$4=="0A" && $2 ~ /:(0050|01BB|0CEA)$/ {busy=1} END{exit !busy}' /proc/net/tcp /proc/net/tcp6; then
        echo 'A web server or database is already listening. Use a fresh server.'
        exit 1
    fi
    cd /opt
    dir=/opt/mirza-connect
    repo=https://github.com/nonnoqteh/mirzabot-iran.git
    exec 9>/run/mirza-connect-bootstrap.lock
    flock -n 9 || exit 1
    umask 022
    if ! command -v git >/dev/null || ! command -v python3 >/dev/null; then
        apt-get update
        apt-get --no-remove install -y git python3 ca-certificates
    fi
    existing=yes
    if [[ ! -e $dir && ! -L $dir ]]; then
        existing=no
        tmp=$(mktemp -d /opt/.mirza-connect-XXXXXXXX)
        trap 'rm -rf -- "$tmp"' EXIT
        git clone --depth 1 --branch main "$repo" "$tmp/src"
        mv -T "$tmp/src" "$dir"
    fi
    [[ ! -L $dir && $(stat -c '%u:%a' "$dir") == 0:755 ]] || { echo 'Check checkout ownership.'; exit 1; }
    cd "$dir"
    [[ $(git remote get-url origin) == "$repo" && -z $(git status --porcelain) ]] || { echo 'Unexpected checkout. Stopping.'; exit 1; }
    if [[ $(git branch --show-current) != main ]]; then
        echo 'Expected a clean main branch. Stopping.'
        exit 1
    fi
    if [[ $existing == yes ]]; then git pull --ff-only origin main; fi
    python3 -I connect.py setup
)
mirza_official
