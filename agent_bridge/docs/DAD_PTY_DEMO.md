# Dad's console PTY demo

On dadscomputer, the authenticated StarTrekBridge route is agent and workspace
`dad-codex`, operation `implement`. Ask it to run this from
`/home/adamsl/agent_blocks` and return stdout:

```bash
python3 adws/dad_pty_demo.py
```

The script creates a controlling PTY for interactive Bash, with its startup
files disabled and a minimal environment. It writes two fixed input lines
to the PTY master, independently verifies each reply, and checks that the
shell is the PTY's foreground process. It sends EOF and reaps the shell.
It then writes a labelled transcript with the captured replies to tty1.
The physical tty1 mirror reads the console width and defaults to eight columns
on each side. An 80-column console has 64 usable columns. Long lines wrap at
that width, and continuation lines receive the same left indent. The clear
prefix, blank lines, and ANSI colors are preserved. Other ANSI controls are
filtered from the display copy. Captured command output stays unchanged.

Set `DAD_TTY_MARGIN` for the left margin and `DAD_TTY_RIGHT_MARGIN` for the
right margin. Both accept nonnegative column counts and must leave room for
content. Set `DAD_TTY_TOP_MARGIN` to override the two blank rows inserted
after each clear. Terminal Saver uses the same settings on Dad's tty1 and
fits each wrapped redraw in the remaining screen rows. Export the overrides
before launching the saver, or set them in the login shell's startup file
to use them across logins. For the replacement monitor, set all three to zero:

```bash
DAD_TTY_MARGIN=0 DAD_TTY_RIGHT_MARGIN=0 DAD_TTY_TOP_MARGIN=0 python3 adws/dad_pty_demo.py
```

Use the same variables when launching `python3 adws/dad_pty_session.py start`.
For a systemd-managed session, set
`Environment=DAD_TTY_MARGIN=0 DAD_TTY_RIGHT_MARGIN=0 DAD_TTY_TOP_MARGIN=0` under `[Service]` in a
user unit drop-in before the next approved start.
The console must be the active VT and have only its original foreground
Bash. Device output may move the visible cursor. Normal keyboard input still
goes to the login shell. Run the demo while Dad is idle at the prompt.

The script has a 15-second deadline and cleans up its own PTY child on
termination or error. If a run fails, check
`cat /sys/class/tty/tty0/active` and
`ps -t tty1 -o pid,sid,pgid,tpgid,stat,comm`. Wait for tty1 to be active
with only its Bash login before retrying. After successful exit there is no
session to stop or reattach to. A later Bridge turn can run the same script
to get a fresh PTY. Screen readback is unavailable to this account. Ask Dad
to confirm visible text if needed.

## Review before adding cross-turn sessions

R46's terminal is an example of a protected, machine-pinned Bridge route
with job IDs, output readback and stop actions. Its Windows presentation
and persistent tmux server are specific to R46. A Dad session would need
reviewed, authenticated start/send/read/stop actions mapped to a separate
local PTY owner. Prefer a bounded lifetime, explicit stop, per-session
ownership, serialized input, bounded output and cleanup on expiry. Project
only safe text to tty1 and suspend mirroring if the active VT or foreground
login changes. A real fullscreen console UI would need coordination with
the existing tty1 login. The current demo has no service, socket, deployment,
or cross-turn session.

## Bounded local session

Use the existing Dad Bridge workspace to run these commands from the repo root.
Each line is a separate CLI invocation. The display actions are optional and
require tty1 to be active with only its idle foreground login Bash.

```bash
python3 adws/dad_pty_session.py start
python3 adws/dad_pty_session.py begin-display
python3 adws/dad_pty_session.py seed
python3 adws/dad_pty_session.py recall
python3 adws/dad_pty_session.py read
python3 adws/dad_pty_session.py show
python3 adws/dad_pty_session.py stop
```

The daemon owns one PTY. Only two fixed command sequences can reach it.
`seed` sets an unexported variable and runs `pwd`. `recall` prints the
variable using Bash's `printf`. Verify the same PID and PTY in every reply.
`read` retrieves the two stored, independently verified replies without
sending input to Bash. `stop` acknowledges after Bash is reaped and the
socket is removed. The default idle timeout is five minutes. Valid actions
renew it up to a 15-minute session limit. Use `start --idle 1` to test expiry.
If it expires, explicitly start a new session and seed it again.

The service and client use the same 0700 runtime directory and 0600
Unix-domain socket under `/run/user/<uid>/dad-pty-session`. Both check
the peer UID. The lock serializes owners. Requests and replies are bounded,
and captured output lives in memory. The same Bash process survives separate
client calls until explicit stop, idle expiry, or the hard lifetime limit.

Use `seed --display` or `recall --display` from an interactive terminal to
render the verified transcript on the client. Each action clears the display
and sends two separate Enter presses to the dedicated Bash PTY, waiting for
its prompt after each press before submitting the fixed command.
`begin-display` opts into physical tty1 mirroring for subsequent commands.
The service writes the clear sequence and initial prompt to tty1 before the
two blank inputs, mirrors each resulting prompt, then mirrors command input
and output. Use `show` to confirm both actions were mirrored. The original
tty1 login retains its foreground and keyboard throughout. Enable mirroring
only while Dad is idle at that login.

## Mandatory AppArmor deployment gate

Keep the service and its Bridge route out of use until EG approves deployment
and the administrator records all checks below, including the reboot repeat.
The policy targets dadscomputer on Ubuntu x86-64, UID 1000, Python 3.14 and
the workspace at `/home/adamsl/agent_blocks`. Review package or path changes
against the allowlist. The service enters the named profile through
`aa-exec` and checks its own enforcing label before touching the runtime
directory. The user service retains `NoNewPrivileges=yes`,
`RestrictAddressFamilies=AF_UNIX`, and its private socket and fixed actions.
Bash and the console-check helper each run with an additional AppArmor
profile stacked on the service profile. The Bash policy provides its own PTY
access and loader dependencies. The helper reads process status to verify
the sole tty1 foreground login. Device access still depends on existing
ownership, and the physical console remains an explicit opt-in.

### Administrator preparation

From the checkout in a root administration session, review all files first.
Compile against the running kernel with the first command, then install and
load the reviewed files. Check that the boot loader service is enabled and
that all three profiles show `enforce`. Use the normal installed AppArmor
service so the profile under `/etc/apparmor.d` is loaded again at boot.

```bash
/usr/sbin/apparmor_parser -QK --warn=all --Werror adws/apparmor/dad-pty-session
install -d -o root -g root -m 0755 /usr/local/lib/dad-pty-session
install -o root -g root -m 0644 adws/dad_pty_session.py adws/dad_pty_demo.py /usr/local/lib/dad-pty-session/
install -o root -g root -m 0644 adws/apparmor/dad-pty-session /etc/apparmor.d/dad-pty-session
/usr/sbin/apparmor_parser -r -K /etc/apparmor.d/dad-pty-session
systemctl is-enabled apparmor.service
/usr/sbin/aa-status
```

Confirm the checked profile has no entry under `/etc/apparmor.d/disable`
or `/etc/apparmor.d/force-complain`. Use the approved checkout version for
the unit and the acceptance script. As Dad's ordinary user, stop any
manually started demo, then install the user unit and start a deployment
test session.

```bash
install -Dm644 adws/systemd/dad-pty-session.service ~/.config/systemd/user/dad-pty-session.service
systemctl --user daemon-reload
systemctl --user start dad-pty-session.service
python3 adws/tests/check_dad_pty_apparmor.py
```

The test reads the actual daemon and Bash PIDs from systemd and the private
socket, then reads their `/proc/<pid>/attr/apparmor/current` labels and
`/proc/<pid>/status`. Expected labels are `dad-pty-session (enforce)` and
`dad-pty-session//&dad-pty-shell (enforce)`, with `NoNewPrivs: 1` and
zero effective capabilities on both. The test verifies the socket's mode
and owner, rejection of arbitrary commands, seed and recall on one shell,
and stop/reap. It also uses the loaded policy for isolated denial probes
against synthetic data, an unrelated executable, and IP and unrelated Unix
sockets. From another ordinary account, verify that reaching
`/run/user/1000/dad-pty-session/session.sock` fails with permission denied
while the deployment test session is running.

For the physical display, start a fresh test session while Dad is idle at
the tty1 prompt. Run `begin-display`, `seed`, `recall`, `show`, and
`stop` as separate client calls as described above. Have Dad confirm the
two prompts, command output and unchanged login foreground. If the loader,
service, helper or probe fails, keep the gate open. Review
`journalctl --user -u dad-pty-session.service` and the administrator's
kernel journal for AppArmor denials before revising the allowlist.

### Reboot and rollback

During an administrator-approved reboot window, record the boot ID
(`cat /proc/sys/kernel/random/boot_id`) before and after. After reboot,
the administrator checks `systemctl is-active apparmor.service` and
`aa-status` for the three enforcing profiles. Dad logs in and manually
starts the unit, then reruns the acceptance script to verify the new
service and child labels and repeat the checks. This on-demand unit has
no automatic startup configuration. Dedicated authenticated Bridge
operations and cross-task verification still require separate review.

To roll back, stop the unit, remove the installed user-unit file and run
`systemctl --user daemon-reload`. Leave the enforcing profile in place.

## Engineering decision — 2026-12-08

Record ID: `dad-pty-monitor-and-worker-2026-12-08`

- **Display decision.** Apply this workaround only to Dad's damaged physical
  monitor. Clear and home the display, then show two blank lines. The PTY
  mirror has independently configurable left and right margins, each defaulting
  to eight columns. Wrap visible lines within the usable width and preserve
  raw command output. For the replacement monitor, set both margins to zero.
- **Confirmed.** EG visually confirmed the left indent on the direct-mirror
  `ls -l` listing. That display test used no interactive shell session. The
  later wrapped listing was written successfully, with physical alignment
  still awaiting visual confirmation.
- **Pending.** The persistent interactive voice shell is inactive. The local
  machine lane has one serial worker. EG wants separate, independent workers
  so voice commands remain responsive while Codex develops. Preserve
  shared-resource locks when adding concurrency.
