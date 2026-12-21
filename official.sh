#!/usr/bin/env bash
# Fresh hosts only. Preserve the terminal for both interactive installers.
# Use the host resolver and the actual installation endpoints. No external
# "is online" service, fixed DNS server or provider-specific mirror is needed.
mirza_preflight() {
    local host url code rc failed=0
    echo 'Checking DNS and outbound HTTPS...'
    for host in github.com raw.githubusercontent.com; do
        if ! timeout 10s getent ahosts "$host" >/dev/null; then
            echo "[FAIL] DNS: cannot resolve $host. Check the system resolver." >&2
            failed=1
            continue
        fi
        echo "[OK] DNS: $host"
        case "$host" in
            github.com) url="https://github.com/nonnoqteh/mirzabot-iran.git/info/refs?service=git-upload-pack" ;;
            raw.githubusercontent.com) url="https://raw.githubusercontent.com/mahdiMGF2/mirzabot/main/install.sh" ;;
        esac
        if code=$(curl -q -sSL --proto '=https' --proto-redir '=https' \
                --connect-timeout 7 --max-time 20 --retry 1 --retry-max-time 25 \
                -o /dev/null -w '%{http_code}' "$url"); then
            if [[ "$code" == 200 ]]; then
                echo "[OK] HTTPS: $host"
                continue
            fi
            echo "[FAIL] HTTPS: $host returned HTTP $code. Check repository access." >&2
        else
            rc=$?
            case "$rc" in
                5|6) echo "[FAIL] DNS: check the resolver and proxy settings for $host." >&2 ;;
                35|60|77) echo "[FAIL] TLS: check the system clock and trusted certificates for $host." >&2 ;;
                *) echo "[FAIL] HTTPS: check outbound TCP 443 to $host (curl $rc)." >&2 ;;
            esac
        fi
        failed=1
    done
    if (( failed )); then
        echo 'Fix the reported network errors and retry. No packages installed.' >&2
        return 1
    fi

    echo 'Checking configured APT repositories and refreshing package lists...'
    if ! timeout 180s apt-get -q update --error-on=any -o Acquire::Retries=1 \
            -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 >/dev/null; then
        echo '[FAIL] APT: check the errors above, configured mirrors, repository signatures and APT locks.' >&2
        echo 'Run apt-get update --error-on=any to diagnose, then retry. No packages installed.' >&2
        return 1
    fi
    echo '[OK] APT repository refresh completed.'
}

mirza_official() (
    set -Eeuo pipefail
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin LC_ALL=C.UTF-8 LANGUAGE=en
    case "${1:-}" in
        '') exec </dev/tty ;;
        --check) ;;
        *) echo 'Usage: bash official.sh [--check]' >&2; exit 2 ;;
    esac
    [[ $EUID == 0 ]] || { echo 'Run as root.'; exit 1; }
    . /etc/os-release
    [[ $ID == ubuntu && ( $VERSION_ID == 24.04 || $VERSION_ID == 26.04 ) && -d /run/systemd/system ]] ||
        { echo 'Use a fresh Ubuntu 24.04 or 26.04 server with systemd.'; exit 1; }
    if [[ ${1:-} == --check ]]; then
        mirza_preflight
        exit 0
    fi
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
    mirza_preflight
    cd /opt
    dir=/opt/mirza-connect
    repo=https://github.com/nonnoqteh/mirzabot-iran.git
    exec 9>/run/mirza-connect-bootstrap.lock
    flock -n 9 || exit 1
    umask 022
    if ! command -v git >/dev/null || ! command -v python3 >/dev/null; then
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
mirza_official "$@"
