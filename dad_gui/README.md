# Dad's monitor and Lady Cash

Ubuntu 26.04.1 amd64, Radeon Wani, nomodeset, simpledrm Unknown-1.
Only 640×480 advertised, no EDID. Native panel size and hardware underscan
are unconfirmed. Leave boot options and output mode alone.
TTY1 GET font ioctl gave 8×16 and stty gave 80×30. dad_pty_demo defaults
and handoff agree on 8 columns each side and 2 rows each top and bottom.
Terminal target x=64..575, y=32..447 inclusive. Chrome uses its own 28 px side and 17 px vertical gaps. i3 gaps apply to tiled windows only.
Fullscreen, floating dialogs, menus and minimum window sizes can escape.

## Visible installation

Run ~/agent_blocks/dad_gui/install from the existing local TTY1 login.
Keep TTY1 active. Authenticate locally, review the simulation and type
yes to proceed. The installer checks Google's signed index and both
SHA256 hashes. It leaves the graphical session stopped. Check the exit
status on screen. For rollback review /var/log/apt/history.log and
simulate removal of only newly installed packages with apt-get -s remove.
Keep pre-existing packages and review dependencies before any removal.
No service or boot changes are needed for the launcher.

## Supervised test after approval

Run dad_gui/start check. Arrange a local return path first. Leave TTY1
logged in, use Ctrl+Alt+F2 and log in locally as adamsl on seat0.
Run ~/agent_blocks/dad_gui/start start there. Rootless Xorg requires
logind device access and working simpledrm modesetting. If startup fails
inspect ~/.local/share/xorg/Xorg.2.log and stop. Do not elevate Xorg.
Check all four edges physically, including tabs and address bar. From a
second shell as adamsl use DISPLAY=:2 i3-msg -t get_tree to check the
browser rect against 584×446 at +28+17. Test typing, menus and reopening
before using real data. Close Chrome or press Alt+Shift+E to end X.
Return with Ctrl+Alt+F1 and verify original login, text and margins.
No autostart. Retire by leaving the launcher unused. The separate profile
~/.local/share/lady-cash can be archived after Chrome exits.

## Lady Cash (lady-cash)

Lady Cash (lady-cash) owns all browser operations on Dad’s computer, including website navigation, page retrieval, search, scraping and extraction of permitted accessible content, scrolling, clicking, tabs, zoom, window controls and browser session management.

Respect site access controls. Keep credentials, cookies and tokens out of prompts, logs and results. Require explicit authorization for each consequential action. Keep CDP local to the private Chrome pipe. Never bypass login, CAPTCHA or paywall restrictions. Confirm the target and effect before submitting forms, sending messages, making purchases or changing account settings.

### Current implementation

The worker accepts only the fixed commands below. General navigation, page retrieval, extraction, search, clicking, tab controls and session lifecycle commands remain pending in this same agent.

EG approved 584×446 centered at (28,17) on 640×480 on Dec 12, 2026.
The launcher reads i3.conf on each start. Leave the old dad-safe-chrome
profile alone. The new Chrome inherits a private CDP pipe with no TCP port.
The only command socket is /run/user/<uid>/lady-cash.sock, owner only.
Use one tab and one tiled window in this dedicated session.

From the project root run
`lancedb_memory/.venv/bin/python adws/lady_cash.py status`.
Other commands are home (Dad Home), current-note, blank, up, down,
zoom-in, zoom-out, zoom-reset (visual scale 1–3), approved (restore),
smaller (544×440), compact (512×416). Navigation and wheel events report
acceptance only. Bounds and scale are read back. No arbitrary URLs,
JavaScript, typing or shell commands are accepted.
