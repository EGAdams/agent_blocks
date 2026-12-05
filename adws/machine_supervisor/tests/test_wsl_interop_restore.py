from machine_supervisor.checks import wsl_interop as check


def _healthy( monkeypatch, restored: bool ):
    monkeypatch.setattr( check.os.path, "exists", lambda path: True )
    monkeypatch.setattr( check, "sockets", lambda: [ "/run/WSL/1_interop" ])
    monkeypatch.setattr( check, "relays", lambda sock: True )
    monkeypatch.setattr( check, "interop_registered", lambda: False )
    monkeypatch.setattr( check, "restore", lambda: restored )


def test_missing_entry_is_restored_and_said( monkeypatch, capsys ):
    _healthy( monkeypatch, True )
    assert check.main() == 0
    assert "restored the missing WSLInterop entry" in capsys.readouterr().out


def test_missing_entry_without_the_rule_fails_with_the_install_command( monkeypatch, capsys ):
    _healthy( monkeypatch, False )
    assert check.main() == 1
    assert "r46_repair/root/install.sh" in capsys.readouterr().out


def test_no_helper_means_no_sudo( monkeypatch ):
    monkeypatch.setattr( check, "HELPER", "/nonexistent/helper" )
    monkeypatch.setattr( check.subprocess, "run", lambda *a, **k: ( _ for _ in ()).throw( AssertionError( "ran" )))
    assert check.restore() is False
