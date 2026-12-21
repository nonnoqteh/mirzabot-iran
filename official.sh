#!/usr/bin/env bash
# Prefer a dedicated server. Preserve the terminal for both interactive installers.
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

# Read-only checks. Never open the panel database or print container settings.
mirza_listeners() {
    local files=(/proc/net/tcp)
    [[ ! -e /proc/net/tcp6 ]] || files+=(/proc/net/tcp6)
    awk '$4=="0A" {split($2,a,":"); print a[2]}' "${files[@]}"
}

mirza_panel_present() {
    [[ -e /usr/local/x-ui || -e /etc/x-ui || -e /usr/bin/x-ui ||
       -e /etc/systemd/system/x-ui.service || -e /usr/lib/systemd/system/x-ui.service ]] ||
        systemctl cat x-ui.service >/dev/null 2>&1
}

mirza_existing() {
    local path
    for path in /var/lib/mirza-ir /opt/mirzabot-iran /root/install.sh /root/confmirza \
        /usr/local/bin/mirza /var/www/html/mirzaprobotconfig /var/lib/mysql \
        /opt/marzban /var/lib/marzban /opt/hiddify-manager /opt/hiddify-config; do
        if [[ -e $path || -L $path ]]; then
            echo "[BLOCK] Existing installation at $path. Use a separate host or the existing manager."
            return 1
        fi
    done
}

mirza_packages() {
    dpkg-query -W -f='${db:Status-Status} ${Package}\n' |
        awk '$1=="installed" && $2 ~ /^(apache2|nginx(-core|-full)?|phpmyadmin|(mysql|mariadb)-server(-[0-9.]+)?)$/ {print $2}'
}

mirza_containers() {
    if [[ -S /var/run/docker.sock ]]; then
        timeout 8s docker --host unix:///var/run/docker.sock ps --format '{{.Image}} {{.Ports}}'
    fi
}

mirza_published() {
    # Docker can group consecutive published ports into a single range.
    awk -v wanted="$1" '{
        for (i=2; i<=NF; i++) {
            if ($i !~ /:[0-9]+(-[0-9]+)?->[0-9]+(-[0-9]+)?\/tcp,?$/) continue
            sub(/->.*/, "", $i)
            sub(/^.*:/, "", $i)
            n=split($i, ports, "-")
            if (ports[1]+0 <= wanted && wanted <= ports[n]+0) found=1
        }
    } END { exit !found }'
}

mirza_host_check() {
    local mode=$1 listeners packages containers port hex failed=0 panel=0 answer
    echo 'Checking local services and TCP ports...'
    if mirza_panel_present; then panel=1; fi
    listeners=$(mirza_listeners) || { echo '[BLOCK] Cannot inspect TCP listeners.'; return 1; }
    packages=$(mirza_packages) || { echo '[BLOCK] Cannot inspect installed packages.'; return 1; }
    containers=$(mirza_containers) || { echo '[BLOCK] Cannot inspect local Docker port mappings.'; return 1; }
    if grep -Eiq '^[^ ]*(3x-ui|3xui|x-ui)' <<<"$containers"; then panel=1; fi
    if (( panel )); then
        echo '[WARN] Possible 3X-UI / x-ui installation detected. Shared hosting is experimental.'
        echo 'Back up the panel and server first. Check inactive inbounds and certificate renewal ports.'
        echo 'Mirza may upgrade packages and change DNS, Apache, UFW and database services.'
        echo 'The optional Telegram route also affects other host applications using system DNS.'
    else
        echo '[INFO] No common 3X-UI markers found. Check custom installations manually.'
    fi
    if [[ -n $packages ]]; then
        echo "[BLOCK] Conflicting installed packages: ${packages//$'\n'/ }"
        failed=1
    fi
    mirza_existing || failed=1
    for port in 80 443 3306 19081; do
        printf -v hex '%04X' "$port"
        if grep -Fxq "$hex" <<<"$listeners" ||
            mirza_published "$port" <<<"$containers"; then
            if [[ $port == 19081 ]]; then
                echo '[WARN] TCP 19081 in use. Tunnel mode needs 127.77.0.1:19081. Direct mode does not.'
            else
                echo "[BLOCK] TCP $port in use. Inspect listeners with ss -lntp and Docker mappings."
                failed=1
            fi
        else
            echo "[OK] TCP $port has no detected listener or published mapping."
        fi
    done
    if (( failed )); then
        echo 'Use a separate host. No service was stopped or reconfigured.'
        return 1
    fi
    if (( panel )) && [[ $mode != report ]]; then
        read -r -p 'Proceed on this shared host after backup? [y/N] ' answer || return 1
        [[ $answer == [yY] || $answer == [yY][eE][sS] ]] || { echo 'Cancelled.'; return 1; }
    fi
    echo 'No blocking conflict detected. The upstream installer performs its own checks.'
}

mirza_official() (
    set -Eeuo pipefail
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin LC_ALL=C.UTF-8 LANGUAGE=en
    case "${1:-}" in
        '') exec </dev/tty ;;
        --check|--check-host) ;;
        --resume-check) exec </dev/tty ;;
        *) echo 'Usage: bash official.sh [--check|--check-host]' >&2; exit 2 ;;
    esac
    [[ $EUID == 0 ]] || { echo 'Run as root.'; exit 1; }
    . /etc/os-release
    [[ $ID == ubuntu && ( $VERSION_ID == 24.04 || $VERSION_ID == 26.04 ) && -d /run/systemd/system ]] ||
        { echo 'Use Ubuntu 24.04 or 26.04 server with systemd.'; exit 1; }
    if [[ ${1:-} == --check ]]; then
        mirza_preflight
        exit 0
    fi
    case ${1:-} in
        --check-host) mirza_host_check report; exit 0 ;;
        --resume-check) mirza_host_check resume; exit 0 ;;
    esac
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
    mirza_host_check install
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
