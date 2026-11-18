# A simulated Raspberry Pi: Debian trixie (what Raspberry Pi OS is based on), user `pi`
# with passwordless sudo, SSH by key only. arm64 by default (emulated by qemu on x86).
# Docker is installed for the swarm, without firewall rules: qemu's user-mode emulation
# cannot program the kernel firewall (nftables or legacy), see README.
FROM debian:trixie-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      openssh-server sudo ca-certificates curl gnupg rsync iptables \
      python3 python3-venv python3-pip \
      iproute2 iputils-ping procps nano less \
 && install -m 0755 -d /etc/apt/keyrings \
 && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
 && echo "deb [signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian trixie stable" \
      > /etc/apt/sources.list.d/docker.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      docker-ce docker-ce-cli containerd.io docker-compose-plugin \
 && rm -rf /var/lib/apt/lists/*

# runc must create namespaces, which qemu's user-mode emulation refuses (clone → EINVAL).
# The official static x86_64 runc runs natively on the host kernel instead; the containers it
# starts stay arm64 (emulated through binfmt), and Docker itself stays arm64 (aarch64 node).
ADD --checksum=sha256:50dcc0b257d724fe07f3852c2dda52340223f038227c7572644eec870741223e \
    https://github.com/opencontainers/runc/releases/download/v1.5.3/runc.amd64 /usr/bin/runc
RUN chmod 755 /usr/bin/runc

# `pi` like on Raspberry Pi OS; '*' = no password, but not a locked account (key login works)
RUN useradd -m -s /bin/bash -G sudo,docker pi \
 && usermod -p '*' pi \
 && echo 'pi ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/pi \
 && chmod 440 /etc/sudoers.d/pi \
 && mkdir -p /run/sshd \
 && printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' \
      > /etc/ssh/sshd_config.d/sim.conf

# No firewall rules (impossible under qemu-user); off 172.17/16 like the nuc (host DNS).
RUN mkdir -p /etc/docker \
 && printf '{\n  "iptables": false,\n  "ip6tables": false,\n  "bip": "10.200.0.1/24",\n  "default-address-pools": [{"base": "10.201.0.0/16", "size": 24}]\n}\n' \
      > /etc/docker/daemon.json

COPY entrypoint.sh /usr/local/bin/sim-entrypoint
RUN chmod 755 /usr/local/bin/sim-entrypoint

EXPOSE 22
ENTRYPOINT ["/usr/local/bin/sim-entrypoint"]
