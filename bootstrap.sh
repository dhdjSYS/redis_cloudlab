#!/bin/bash
# Bootstrap installs Redis 7.x and memtier_benchmark on every node.
# Runs once at instantiation. Does NOT start redis-server - the experimenter
# launches it manually per run with the persistence config under test, so
# settings can be swapped between runs without re-imaging.
set -euxo pipefail

export DEBIAN_FRONTEND=noninteractive

apt-get update
apt-get install -y \
    curl gnupg lsb-release ca-certificates \
    build-essential autoconf automake pkg-config \
    libpcre3-dev libevent-dev libssl-dev zlib1g-dev \
    git sysstat htop jq

# ---------------------------------------------------------------------------
# Redis 7.x from upstream APT repo (Ubuntu 22.04 ships an older version).
# ---------------------------------------------------------------------------
curl -fsSL https://packages.redis.io/gpg \
    | gpg --dearmor -o /usr/share/keyrings/redis-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/redis-archive-keyring.gpg] https://packages.redis.io/deb $(lsb_release -cs) main" \
    > /etc/apt/sources.list.d/redis.list

apt-get update
apt-get install -y redis

# Disable the default systemd unit. We want full control over how redis-server
# is launched (which config file, where the AOF/RDB files live, etc).
systemctl disable --now redis-server || true

# ---------------------------------------------------------------------------
# memtier_benchmark from source (no Ubuntu package available).
# ---------------------------------------------------------------------------
cd /opt
if [ ! -d memtier_benchmark ]; then
    git clone --depth 1 https://github.com/RedisLabs/memtier_benchmark.git
fi
cd memtier_benchmark
autoreconf -ivf
./configure
make -j"$(nproc)"
make install

# ---------------------------------------------------------------------------
# Working directory for per-run configs and data files.
# ---------------------------------------------------------------------------
mkdir -p /var/lib/redis-exp
chown -R "$(logname 2>/dev/null || echo root)":"$(logname 2>/dev/null || echo root)" /var/lib/redis-exp || true

echo "bootstrap complete on $(hostname)"
