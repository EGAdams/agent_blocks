"""The BATI Windows Tailscale check, over status and prefs JSON as the tools print them."""
from machine_supervisor.checks.bati_windows_tailscale import admin_line, sqmc_line, state_line

SQMC = {"Peer": {"nodekey:a": {"HostName": "desktop-2obsqmc", "TailscaleIPs": ["100.102.209.100"], "Online": True}}}


def test_only_running_is_healthy_and_the_stuck_state_is_named():
    assert state_line({"BackendState": "Running"})[0] is True
    ok, text = state_line({"BackendState": "NoState"})
    assert not ok and "NoState" in text


def test_sqmc_must_be_an_online_peer():
    assert sqmc_line(SQMC)[0] is True
    offline = {"Peer": {"k": {**SQMC["Peer"]["nodekey:a"], "Online": False}}}
    assert sqmc_line(offline)[0] is False
    assert sqmc_line({"Peer": None})[0] is False


def test_the_admin_line_catches_a_dead_channel_and_unattended_mode_being_off():
    assert admin_line(None)[0] is False
    ok, text = admin_line({"ForceDaemon": False})
    assert not ok and "unattended" in text
    assert admin_line({"ForceDaemon": True})[0] is True


# --- self-repair and mail -------------------------------------------------------------------------------------

import json

from machine_supervisor.checks import bati_windows_tailscale as check

DOWN = [(False, "state: Windows Tailscale is NoState"), (True, "sqmc: ok"), (True, "admin: ok")]
UP = [(True, "state: Windows Tailscale is Running"), (True, "sqmc: ok"), (True, "admin: ok")]


def test_only_a_down_client_or_unattended_off_is_ours_to_repair():
    assert check.needs_repair(DOWN)
    assert check.needs_repair([(False, "admin: unattended mode is off (ForceDaemon=false); x")])
    assert not check.needs_repair([(False, "sqmc: DESKTOP-2OBSQMC is offline from Windows")])
    assert not check.needs_repair([(False, "admin: the SSH key did not open an elevated PowerShell")])


def test_cooldowns():
    assert check.due({}, "repair_at", 600, 1000.0)
    assert not check.due({"repair_at": 700.0}, "repair_at", 600, 1000.0)
    assert check.due({"repair_at": 300.0}, "repair_at", 600, 1000.0)


def run_main(monkeypatch, tmp_path, looks, channel=True, state=None):
    """main() with Windows, ssh, the clock and the mailer faked. Returns (exit code, mails, ssh commands)."""
    mails, ran, seen = [], [], iter(looks)
    monkeypatch.setattr(check, "STATE", tmp_path / "state.json")
    if state:
        (tmp_path / "state.json").write_text(json.dumps(state))
    monkeypatch.setattr(check, "windows_gateway", lambda: "172.30.160.1")
    monkeypatch.setattr(check, "look", lambda gateway: (next(seen), channel))
    monkeypatch.setattr(check, "ssh_argv", lambda gateway, remote: ["ssh", remote])
    monkeypatch.setattr(check, "SETTLE", 0)
    monkeypatch.setattr(check.subprocess, "run", lambda argv, **kw: ran.append(argv))
    monkeypatch.setattr(check, "mail", lambda subject, body: mails.append((subject, body)))
    return check.main(), mails, ran


def test_a_down_client_is_repaired_once_with_the_one_fixed_command_and_eg_is_told(monkeypatch, tmp_path):
    code, mails, ran = run_main(monkeypatch, tmp_path, [DOWN, UP])
    assert code == 0 and len(ran) == 1 and ran[0][1] == check.REPAIR_CMD
    assert "set --unattended" in check.REPAIR_CMD and "logout" not in check.REPAIR_CMD
    assert len(mails) == 1 and "repaired" in mails[0][0] and "NoState" in mails[0][1]


def test_a_healthy_machine_does_nothing_and_says_nothing(monkeypatch, tmp_path):
    code, mails, ran = run_main(monkeypatch, tmp_path, [UP])
    assert (code, mails, ran) == (0, [], [])


def test_a_repair_that_fails_exits_1_and_mails_once_per_cooldown(monkeypatch, tmp_path):
    code, mails, ran = run_main(monkeypatch, tmp_path, [DOWN, DOWN])
    assert code == 1 and len(ran) == 1 and len(mails) == 1 and "not repaired" in mails[0][0]
    code, mails, ran = run_main(monkeypatch, tmp_path, [DOWN])        # next cron tick: state file now has both stamps
    assert code == 1 and ran == [] and mails == []


def test_no_admin_channel_means_no_repair_attempt_but_one_mail(monkeypatch, tmp_path):
    code, mails, ran = run_main(monkeypatch, tmp_path, [DOWN], channel=False)
    assert code == 1 and ran == [] and len(mails) == 1
