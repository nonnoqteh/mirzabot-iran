#!/usr/bin/env bash
# Run from a terminal. Read the entire function before executing a piped download.
bootstrap_mirza() (
    set -Eeuo pipefail
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin
    export LC_ALL=C.UTF-8 LANGUAGE=en
    umask 022
    fail() { echo "$*" >&2; exit 1; }
    (( EUID == 0 )) || fail 'Run as root or use sudo.'
    exec </dev/tty
    . /etc/os-release
    [[ $ID == ubuntu && ( $VERSION_ID == 24.04 || $VERSION_ID == 26.04 ) && -d /run/systemd/system ]] ||
        fail 'Ubuntu 24.04 or 26.04 with systemd required.'
    cd /opt
    dir=/opt/mirzabot-iran
    state=/var/lib/mirza-ir
    repo=https://github.com/nonnoqteh/mirzabot-iran.git
    exec 9>/run/mirza-ir-install.lock
    flock -n 9 || fail 'Another installation is already running.'
    [[ ! -L $dir && ! -L $state ]] || fail 'Unexpected symlink.'
    if [[ -f $state/quick-ready ]]; then
        echo 'Already installed. Check the service status with'
        echo "python3 $dir/manage.py status"
        exit 0
    fi
    if [[ -e $dir || -e $state ]]; then
        [[ -f $state/quick-started && $(stat -c '%u:%a' "$state") == 0:700 ]] ||
            fail 'Existing installation found. No files changed. See the manual setup guide.'
    fi
    if [[ ! -f $state/app/config.json ]]; then
        if awk '$4=="0A" && $2 ~ /:(0050|01BB)$/ {busy=1} END{exit !busy}' /proc/net/tcp /proc/net/tcp6; then
            fail 'Port 80 or 443 is in use. See the existing Caddy guide in the README.'
        fi
    fi
    echo '[1/4] Checking Ubuntu and Docker'
    packages=()
    for pkg in git curl ca-certificates python3 gzip; do
        [[ $(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || :) == 'install ok installed' ]] || packages+=("$pkg")
    done
    fresh=no
    if ! command -v docker >/dev/null; then
        packages+=(docker.io docker-compose-v2 docker-buildx)
        fresh=yes
    elif ! docker compose version >/dev/null 2>&1; then
        if dpkg-query -W -f='${Status}' docker.io 2>/dev/null | grep -q 'ok installed'; then
            packages+=(docker-compose-v2)
        else
            packages+=(docker-compose-plugin)
        fi
    fi
    if (( ${#packages[@]} )); then
        export DEBIAN_FRONTEND=noninteractive
        apt-get -o Acquire::Retries=3 update
        apt-get --no-remove --no-upgrade install -y "${packages[@]}"
    fi
    if [[ $fresh == yes ]]; then systemctl enable --now docker; fi
    docker info >/dev/null || fail 'Docker is not running. Check systemctl status docker.'
    docker compose up --help | grep -q -- '--wait-timeout' || fail 'Update Docker Compose first.'
    echo '[2/4] Preparing Mirza'
    if [[ ! -d $state ]]; then
        mkdir -m 700 "$state"
        touch "$state/quick-started"
    fi
    if [[ ! -e $dir ]]; then
        tmp=$(mktemp -d /opt/.mirza-XXXXXXXX)
        trap 'rm -rf -- "$tmp"' EXIT
        git clone --depth 1 --branch main "$repo" "$tmp/src"
        mv -T "$tmp/src" "$dir"
    fi
    cd "$dir"
    [[ $(git remote get-url origin) == "$repo" && -z $(git status --porcelain) ]] || fail 'Check local repository changes.'
    echo '[3/4] Bot setup'
    python3 -I manage.py quick
    python3 -I manage.py link || echo "Use python3 manage.py menu"
    echo '[4/4] Done'
)
bootstrap_mirza
