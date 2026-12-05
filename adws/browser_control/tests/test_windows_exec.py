"""WindowsCommand: names /init only while the WSLInterop entry is missing. No Windows program runs."""
from browser_control.windows_exec import WindowsCommand

EXE = "/mnt/c/Windows/System32/cmd.exe"


def test_registered_runs_the_program_itself(tmp_path):
    (tmp_path / "WSLInterop").write_text("enabled")
    (tmp_path / "init").write_text("")
    assert WindowsCommand(str(tmp_path), str(tmp_path / "init")).argv(EXE, "/c", "exit") == [EXE, "/c", "exit"]


def test_missing_entry_goes_through_init(tmp_path):
    init = tmp_path / "init"
    init.write_text("")
    assert WindowsCommand(str(tmp_path), str(init)).argv(EXE, "/c") == [str(init), EXE, "cmd.exe", "/c"]


def test_not_wsl_is_left_alone(tmp_path):
    assert WindowsCommand(str(tmp_path), str(tmp_path / "none")).argv(EXE) == [EXE]
