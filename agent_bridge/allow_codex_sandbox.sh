#!/bin/sh
# Run with sudo on Dad's computer:  sudo sh allow_codex_sandbox.sh apply   (or: undo)
#
# Codex runs each command in its own sandbox, inside the Bridge's bubblewrap jail. Ubuntu's AppArmor profile
# `bwrap-userns-restrict` denies capabilities to anything started under bubblewrap, so that inner sandbox cannot
# start. `apply` swaps that profile for one that leaves /usr/bin/bwrap unrestricted, for every user of it on this
# computer. The machine-wide user-namespace restriction (sysctl) is not changed. `undo` puts Ubuntu's profile back.
set -eu
OLD=/etc/apparmor.d/bwrap-userns-restrict
NEW=/etc/apparmor.d/bwrap
OFF=/etc/apparmor.d/disable/bwrap-userns-restrict
case "${1:-}" in
  apply)
    [ ! -e "$NEW" ] || { echo "$NEW already exists; nothing changed"; exit 1; }
    apparmor_parser -R "$OLD"
    ln -s "$OLD" "$OFF"
    printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' \
      'profile bwrap /usr/bin/bwrap flags=(unconfined) {' '  userns,' '}' > "$NEW"
    apparmor_parser -r "$NEW"
    echo "applied: /usr/bin/bwrap is no longer restricted" ;;
  undo)
    [ -e "$NEW" ] && { apparmor_parser -R "$NEW"; rm "$NEW"; }
    rm -f "$OFF"
    apparmor_parser -r "$OLD"
    echo "undone: Ubuntu's bwrap restriction is back" ;;
  *) echo "usage: sudo sh $0 apply|undo"; exit 2 ;;
esac
