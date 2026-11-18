#!/bin/sh
# Host keys are generated once per container (they survive restarts, not a reset),
# then the keys from the host are installed for $SIM_USER, dockerd is started when the
# machine has Docker (the nuc), and sshd runs in the foreground.
set -e
U=${SIM_USER:-pi}

ssh-keygen -A >/dev/null
install -d -m 700 -o "$U" -g "$U" "/home/$U/.ssh"
install -m 600 -o "$U" -g "$U" /sim/authorized_keys "/home/$U/.ssh/authorized_keys"

# The nuc gets its own key pair, authorized on the Pis: `ssh rpi1` from the nuc logs in as pi.
if [ -f /sim/nuc/id_ed25519 ]; then
  install -m 600 -o "$U" -g "$U" /sim/nuc/id_ed25519 "/home/$U/.ssh/id_ed25519"
  install -m 644 -o "$U" -g "$U" /sim/nuc/id_ed25519.pub "/home/$U/.ssh/id_ed25519.pub"
  printf 'Host rpi1 rpi2 rpi3 rpi4 rpi5\n  User pi\n  # host keys change on every reset\n  StrictHostKeyChecking no\n  UserKnownHostsFile /dev/null\n  LogLevel ERROR\n' \
    > "/home/$U/.ssh/config"
  chown "$U:$U" "/home/$U/.ssh/config"
  chmod 600 "/home/$U/.ssh/config"
fi

if command -v dockerd >/dev/null; then
  # cgroup v2 nesting (as in Docker's own dind image): move our processes out of the root
  # cgroup so dockerd can enable the controllers for its containers.
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    mkdir -p /sys/fs/cgroup/init
    xargs -rn1 < /sys/fs/cgroup/cgroup.procs > /sys/fs/cgroup/init/cgroup.procs 2>/dev/null || true
    sed -e 's/ / +/g' -e 's/^/+/' < /sys/fs/cgroup/cgroup.controllers \
      > /sys/fs/cgroup/cgroup.subtree_control 2>/dev/null || true
  fi
  rm -f /var/run/docker.pid
  dockerd > /var/log/dockerd.log 2>&1 &
fi

exec /usr/sbin/sshd -D -e
