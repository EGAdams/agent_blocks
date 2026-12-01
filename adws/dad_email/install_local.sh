#!/bin/bash
# Install the reviewed helper on Dad's computer. This script handles no passwords.
set -euo pipefail

if [[ "$(hostname)" != dadscomputer || "$EUID" != 0 ]]; then
    echo "Run this installer with sudo on dadscomputer." >&2
    exit 1
fi

source_dir=/home/adamsl/agent_blocks/adws/dad_email
if ! getent passwd dadmail >/dev/null; then
    useradd --system --user-group --home-dir /var/lib/dad-email --shell /usr/sbin/nologin dadmail
fi
IFS=: read -r account _ uid _ _ home shell < <(getent passwd dadmail)
if [[ "$account" != dadmail || "$uid" == 0 || "$home" != /var/lib/dad-email || "$shell" != /usr/sbin/nologin ]]; then
    echo "The existing dadmail account does not match the dedicated mailbox account." >&2
    exit 1
fi

install -d -m 0700 -o dadmail -g dadmail /var/lib/dad-email
install -d -m 0755 -o root -g root /opt/dad-email /opt/dad-email/dad_email
install -m 0755 -o root -g root "$source_dir/run_helper.py" /opt/dad-email/run_helper.py
install -m 0644 -o root -g root \
    "$source_dir"/{__init__,helper,requests,service,storage,transport}.py /opt/dad-email/dad_email/

policy=$(mktemp /etc/sudoers.d/.dad-email.XXXXXXXX)
trap 'rm -f -- "$policy"' EXIT
# sudo-rs has no terminal I/O logging options. Disable them for configure
# when the host uses classic sudo.
sudo_version=$(sudo --version)
if [[ "$sudo_version" != sudo-rs* ]]; then
    cat >> "$policy" <<'POLICY'
Cmnd_Alias DAD_EMAIL_CONFIGURE = /opt/dad-email/run_helper.py configure
Defaults!DAD_EMAIL_CONFIGURE !log_input, !log_output
POLICY
fi
cat >> "$policy" <<'POLICY'
adamsl ALL=(dadmail) NOPASSWD: NOSETENV: /opt/dad-email/run_helper.py run, /opt/dad-email/run_helper.py check
POLICY
chmod 0440 "$policy"
visudo -cf "$policy"
mv -fT -- "$policy" /etc/sudoers.d/dad-email
echo "Dad Email helper installed."
