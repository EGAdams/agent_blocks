#!/bin/sh
# Run once with sudo. Installs the helper and its sudoers rule, then restores the entry.
set -eu
[ "$(id -u)" -eq 0 ] || { echo "run with sudo" >&2; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
visudo -cf "$here/r46-wslinterop.sudoers"
install -o root -g root -m 0755 "$here/r46-register-wslinterop" /usr/local/sbin/r46-register-wslinterop
install -o root -g root -m 0440 "$here/r46-wslinterop.sudoers" /etc/sudoers.d/r46-wslinterop
/usr/local/sbin/r46-register-wslinterop
