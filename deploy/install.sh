#!/usr/bin/env bash
# Install or update Manupub on an Ubuntu or Debian server. Run as root from a
# clone at /opt/manupub/app. Safe to run again after "git pull".
set -euo pipefail

APP=/opt/manupub/app
BASE=/opt/manupub
CHECKER_SHA=33350c61038e71dfb3d45a76aed04bf5481e6d5500cb780f6e98db8bbd15a28c
UV_VERSION=0.9.7

[ "$(id -u)" = 0 ] || { echo "Run as root."; exit 1; }
[ "$(cd "$(dirname "$0")/.." && pwd)" = "$APP" ] || { echo "Clone the project to $APP first."; exit 1; }
umask 022

echo "== System packages"
apt-get update
apt-get install -y bubblewrap default-jdk-headless curl unzip xz-utils ca-certificates
command -v redis-server >/dev/null || apt-get install -y redis-server
redis_major=$(redis-server --version | sed -E 's/.*v=([0-9]+).*/\1/')
[ "$redis_major" -ge 7 ] || { echo "Redis 7 or newer is required."; exit 1; }

# Ubuntu 24.04 blocks the sandbox unless bubblewrap is allowed by name.
if [ -f /proc/sys/kernel/apparmor_restrict_unprivileged_userns ] && [ ! -e /etc/apparmor.d/bwrap ]; then
  cat > /etc/apparmor.d/bwrap <<'PROFILE'
abi <abi/4.0>,
include <tunables/global>
profile bwrap /usr/bin/bwrap flags=(unconfined) {
  userns,
}
PROFILE
  apparmor_parser -r /etc/apparmor.d/bwrap
fi

id manupub-app >/dev/null 2>&1 || useradd --system --user-group --create-home --home-dir /var/lib/manupub manupub-app
install -d -o manupub-app -g manupub-app -m 700 /var/lib/manupub/jobs

echo "== Python"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if [ ! -x "$BASE/uv/uv" ]; then
  name=uv-$(uname -m)-unknown-linux-gnu.tar.gz
  url=https://github.com/astral-sh/uv/releases/download/$UV_VERSION/$name
  curl -fsSL -o "$tmp/$name" "$url"
  curl -fsSL -o "$tmp/$name.sha256" "$url.sha256"
  (cd "$tmp" && sha256sum -c "$name.sha256")
  mkdir -p "$BASE/uv"
  tar -xzf "$tmp/$name" -C "$BASE/uv" --strip-components=1
fi
export UV_PYTHON_INSTALL_DIR=$BASE/python
[ -x "$BASE/venv/bin/python" ] || "$BASE/uv/uv" venv --python 3.12 "$BASE/venv"
"$BASE/uv/uv" pip install --python "$BASE/venv/bin/python" -r "$APP/requirements.txt"

echo "== Book checker and document tools"
if [ ! -f "$BASE/checker/epubcheck-5.4.0/epubcheck.jar" ]; then
  curl -fsSL -o "$tmp/checker.zip" https://github.com/w3c/epubcheck/releases/download/v5.4.0/epubcheck-5.4.0.zip
  echo "$CHECKER_SHA  $tmp/checker.zip" | sha256sum -c
  mkdir -p "$BASE/checker"
  unzip -qo "$tmp/checker.zip" -d "$BASE/checker"
fi
"$BASE/venv/bin/python" "$APP/tools/install_poi.py"
"$BASE/venv/bin/python" "$APP/tools/install_ocr.py"

echo "== Website"
if [ ! -x "$BASE/node/bin/node" ]; then
  case $(uname -m) in x86_64) arch=x64 ;; aarch64) arch=arm64 ;; *) echo "Unsupported processor."; exit 1 ;; esac
  dist=https://nodejs.org/dist/latest-v22.x
  curl -fsSL -o "$tmp/SHASUMS256.txt" "$dist/SHASUMS256.txt"
  line=$(grep "linux-$arch.tar.xz\$" "$tmp/SHASUMS256.txt")
  file=${line##* }
  curl -fsSL -o "$tmp/$file" "$dist/$file"
  (cd "$tmp" && echo "$line" | sha256sum -c)
  mkdir -p "$BASE/node"
  tar -xJf "$tmp/$file" -C "$BASE/node" --strip-components=1
fi
(cd "$APP/apps/web" && PATH="$BASE/node/bin:$PATH" npm ci && PATH="$BASE/node/bin:$PATH" npm run build)
chmod -R a+rX "$BASE"

echo "== Settings"
install -d -m 755 /etc/manupub
if [ ! -f /etc/manupub/common.env ]; then
  cat > /etc/manupub/common.env <<'SETTINGS'
MANUPUB_PROFILE=production
MANUPUB_ORIGIN=https://manupub.com
MANUPUB_PROXY=127.0.0.1
MANUPUB_REDIS=redis://127.0.0.1:6379/3
MANUPUB_STORAGE=/var/lib/manupub/jobs
EPUBCHECK_JAR=/opt/manupub/checker/epubcheck-5.4.0/epubcheck.jar
SETTINGS
fi
if [ ! -f /etc/manupub/api.env ]; then
  (umask 077; printf 'TURNSTILE_SITE_KEY=\nTURNSTILE_SECRET=\nRESEND_API_KEY=\n' > /etc/manupub/api.env)
fi

echo "== Services"
cp "$APP"/deploy/systemd/* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now redis-server
if grep -qE '^TURNSTILE_SECRET=.+' /etc/manupub/api.env && grep -qE '^TURNSTILE_SITE_KEY=.+' /etc/manupub/api.env; then
  units="manupub-api manupub-worker@standard manupub-worker@heavy manupub-cleanup"
  systemctl enable $units
  systemctl restart $units
  echo "Started. Wait a minute, then run: curl http://127.0.0.1:8000/health/ready"
else
  echo "Add the Turnstile keys to /etc/manupub/api.env, then run this script again."
fi
