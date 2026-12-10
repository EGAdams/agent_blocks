"""The probes that watch the supervisor's own machinery: todos, held mail, ADW crashes, disk, other machines' watches.
Offline: real files under tmp_path, a fixed clock, and a stand-in for ssh."""
import json
from datetime import datetime, timedelta, timezone

from machine_supervisor import envelopes
from machine_supervisor.adapters import self_probes
from machine_supervisor.adapters.handoffs import FileHandoffBoxes
from machine_supervisor.adapters.runtime import Ran
from machine_supervisor.adapters.self_probes import AdwLogProbe, DiskProbe, HeartbeatProbe, HeldMailProbe, StalledAdwProbe, TodoAgeProbe
from machine_supervisor.adapters.stores import FileOutbox
from machine_supervisor.models import Check, Mail

from .fakes import catalog

START = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, at: datetime = START) -> None:
        self.at = at

    def now(self) -> datetime:
        return self.at

    def sleep(self, seconds: float) -> None:
        self.at += timedelta(seconds=seconds)


def check(kind: str, **more) -> Check:
    return Check(name=kind, kind=kind, **more)


def test_a_todo_that_waits_too_long_fails_and_a_deferred_one_does_not(tmp_path):
    boxes, clock = FileHandoffBoxes(tmp_path / "handoffs"), Clock()
    probe = TodoAgeProbe(boxes, clock, agent_timeout=900)
    assert probe.look(check("todos")).ok
    boxes.receive(envelopes.request("chatgpt-bridge", "supervisor-dad", "todo", "x", {}, 50, START))
    deferred = {"not_before": (START + timedelta(minutes=50)).isoformat()}         # waiting out a usage limit
    boxes.receive(envelopes.request("operator", "supervisor-dad", "todo", "y", deferred, 50, START))
    boxes.receive(envelopes.request("supervisor-sqmc", "supervisor-dad", "ask", "z", {}, 50, START))   # not a todo
    clock.at = START + timedelta(minutes=29)
    assert probe.look(check("todos")).ok
    clock.at = START + timedelta(minutes=31)
    late = probe.look(check("todos"))
    assert not late.ok and late.detail.count("queued, not started") == 1 and "31 min" in late.detail
    clock.at = START + timedelta(minutes=81)
    assert probe.look(check("todos")).detail.count("queued, not started") == 2


def test_a_todo_in_process_past_the_agent_timeout_fails(tmp_path):
    boxes = FileHandoffBoxes(tmp_path / "handoffs")
    todo = envelopes.request("chatgpt-bridge", "supervisor-dad", "todo", "x", {}, 50, START)
    boxes.receive(todo)
    taken = boxes.claim(todo.id)
    since = taken.dequeued_at or taken.created_at
    clock = Clock(since + timedelta(minutes=44))                   # 15 min timeout + 30 min allowance not used up
    probe = TodoAgeProbe(boxes, clock, agent_timeout=900)
    assert probe.look(check("todos")).ok
    clock.at = since + timedelta(minutes=46)
    assert "in process for 46 min" in probe.look(check("todos")).detail


def test_held_mail_fails_only_when_the_oldest_is_older_than_allowed(tmp_path):
    outbox = FileOutbox(tmp_path / "outbox")
    stamp = (tmp_path / "outbox")
    stamp.mkdir()
    (stamp / "20261127T100000Z_aaaaaaaa.json").write_text(Mail(subject="BATI: x failed", body="b").model_dump_json())
    probe = HeldMailProbe(outbox, Clock())
    assert not probe.look(check("held-mail", minutes=60)).ok
    said = probe.look(check("held-mail", minutes=180))
    assert said.ok and "1 held, oldest 2 h 0 min: BATI: x failed" == said.detail
    assert HeldMailProbe(FileOutbox(tmp_path / "none"), Clock()).look(check("held-mail")).ok


def test_held_mail_with_a_notification_id_has_a_readable_age_and_sorts_by_when_it_was_held(tmp_path):
    """Found live on R46, 2026-12-10: the watchdog's first held mail, `n_<id>.json`, read as "an unreadable name"
    and failed the check, and it sorted after every timestamped mail whatever its age."""
    outbox = FileOutbox(tmp_path / "outbox")
    key = outbox.hold(Mail(subject="[R46 watchdog] x: recovered", body="b", notification_id="wd-r46-abc-20261210"))
    assert outbox.hold(Mail(subject="again", body="b", notification_id="wd-r46-abc-20261210")) == key
    held = datetime.strptime(key[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    said = HeldMailProbe(outbox, Clock(held + timedelta(minutes=5))).look(check("held-mail", minutes=60))
    assert said.ok and said.detail == "1 held, oldest 5 min: [R46 watchdog] x: recovered"
    (tmp_path / "outbox" / "20200101T000000Z_aaaaaaaa.json").write_text(Mail(subject="older", body="b").model_dump_json())
    assert [k for k, _ in outbox.pending()][0] == "20200101T000000Z_aaaaaaaa.json"
    outbox.drop(key)
    assert (tmp_path / "outbox" / "sent_ids" / "wd-r46-abc-20261210").exists()
    outbox.hold(Mail(subject="after sent", body="b", notification_id="wd-r46-abc-20261210"))
    assert [m.subject for _, m in outbox.pending()] == ["older"]


def test_a_mail_held_under_the_old_name_keeps_its_identity_and_gains_its_time(tmp_path):
    folder = tmp_path / "outbox"
    folder.mkdir()
    (folder / "n_esc-1.json").write_text(Mail(subject="old", body="b", notification_id="esc-1").model_dump_json())
    outbox = FileOutbox(folder)
    key = outbox.hold(Mail(subject="old", body="b", notification_id="esc-1"))
    assert key.endswith("_n_esc-1.json") and [k for k, _ in outbox.pending()] == [key]
    assert HeldMailProbe(outbox, Clock(datetime.now(timezone.utc))).look(check("held-mail", minutes=60)).ok
    outbox.drop(key)
    assert (folder / "sent_ids" / "esc-1").exists() and outbox.pending() == []


LOG = """adw_id: 11111111
[11111111] mail --flush on SQMC
Traceback (most recent call last):
  File "x.py", line 1
ModuleNotFoundError: No module named 'pydantic'
adw_id: 22222222
[22222222] todo --work on SQMC
1 todo(s) touched
adw_id: 33333333
[33333333] supervise 20261127T173520Z-sqmc-48db9e on SQMC
incident 20261127T173520Z-sqmc-48db9e: rung 1
"""


def test_the_latest_run_of_an_adw_must_not_have_crashed(tmp_path):
    (tmp_path / "background.log").write_text(LOG)
    probe = AdwLogProbe(tmp_path)
    crashed = probe.look(check("adw-log"))
    assert not crashed.ok and "mail --flush [11111111]: ModuleNotFoundError" in crashed.detail
    assert "todo --work" not in crashed.detail and "supervise" not in crashed.detail
    with open(tmp_path / "background.log", "a") as log:          # the same ADW ran again, cleanly
        log.write("adw_id: 44444444\n[44444444] mail --flush on SQMC\n1 of 1 held mails sent\n")
    fixed = probe.look(check("adw-log"))
    assert fixed.ok and "3 ADWs" in fixed.detail
    assert AdwLogProbe(tmp_path / "nothing").look(check("adw-log")).ok


def test_disk_space_below_the_floor_fails(tmp_path):
    assert DiskProbe().look(check("disk", target=str(tmp_path), free_gb=0)).ok
    assert not DiskProbe().look(check("disk", target=str(tmp_path), free_gb=10 ** 9)).ok
    assert not DiskProbe().look(check("disk", target=str(tmp_path / "missing"))).ok


def test_another_machines_watch_must_have_run_lately(tmp_path, monkeypatch):
    table = catalog(tmp_path, me="SQMC")                          # BATI is always on, R46 is not
    answers = {}
    seen = []

    def fake_run(argv, timeout, **_):
        seen.append(argv)
        return answers[argv[-2].split("@")[-1]]                  # ssh ... user@host 'command'


    monkeypatch.setattr(self_probes, "run", fake_run)
    probe = HeartbeatProbe(table)
    answers["10.0.0.1"] = Ran(code=0, out="1795800600 1795800300\n")          # 5 minutes old
    fresh = probe.look(check("heartbeat", target="BATI", minutes=10))
    assert fresh.ok and "5 min ago" in fresh.detail and "watch_state.json" in seen[-1][-1]
    answers["10.0.0.1"] = Ran(code=0, out="1795800600 1795799400\n")          # 20 minutes old
    assert not probe.look(check("heartbeat", target="BATI", minutes=10)).ok
    answers["10.0.0.1"] = Ran(code=0, out="1795800600\n", err="stat: cannot stat")
    assert "never saved" in probe.look(check("heartbeat", target="BATI")).detail
    answers["10.0.0.1"] = Ran(code=255, err="Connection timed out")
    assert not probe.look(check("heartbeat", target="BATI")).ok
    answers["10.0.0.3"] = Ran(code=255, err="Connection timed out")
    off = probe.look(check("heartbeat", target="R46"))
    assert off.ok and "switched off" in off.detail
    assert not probe.look(check("heartbeat", target="NOPE")).ok


def test_every_check_in_the_real_table_has_a_probe_and_dad_holds_no_mail_check():
    from machine_supervisor import kit
    from pathlib import Path
    table = json.loads((Path(kit.__file__).parent / "machines.json").read_text())
    kinds = {"http", "unit", "tcp", "command", "todos", "held-mail", "adw-log", "stalled-adw", "disk", "heartbeat",
             "watchdog"}
    names = {m["name"]: [c for c in m["checks"]] for m in table["machines"]}
    assert all(c["kind"] in kinds for checks in names.values() for c in checks)
    for machine in names:
        assert {"todos", "adw-log", "stalled-adw", "disk", "watchdog"} <= {c["name"] for c in names[machine]}
    assert all(m["watchdog"]["units"] for m in table["machines"])         # each watchdog restarts its Bridge worker
    assert "held-mail" not in {c["name"] for c in names["DAD"]}         # no route out: it would never pass
    watched = {c["target"] for checks in names.values() for c in checks if c["kind"] == "heartbeat"}
    assert watched == {"BATI", "SQMC", "R46", "DAD"}                     # every watch is watched by another machine


def test_a_run_left_open_past_its_minutes_is_stalled_and_an_old_record_is_only_counted(tmp_path):
    import sqlite3
    database, clock = tmp_path / "sssf.db", Clock()
    assert StalledAdwProbe(database, clock, booted=lambda: None).look(check("stalled-adw")).ok   # no record yet
    link = sqlite3.connect(database)
    link.execute("CREATE TABLE sessions (adw_id TEXT, adw_name TEXT, status TEXT, started_at TEXT)")
    stamp = lambda ago: (START - ago).isoformat()
    link.executemany("INSERT INTO sessions VALUES (?,?,?,?)", [
        ("aaaaaaaa", "adw_cashy_status", "success", stamp(timedelta(hours=3))),
        ("bbbbbbbb", "adw_cashy_list_accounts", "running", stamp(timedelta(minutes=5))),
        ("cccccccc", "adw_notes_review", "running", stamp(timedelta(days=21)))])
    link.commit(); link.close()
    probe = StalledAdwProbe(database, clock, booted=lambda: None)          # this host's own boot time stays out
    quiet = probe.look(check("stalled-adw", minutes=20))
    assert quiet.ok and "1 abandoned" in quiet.detail
    clock.at = START + timedelta(minutes=30)
    hung = probe.look(check("stalled-adw", minutes=20))
    assert not hung.ok and "adw_cashy_list_accounts [bbbbbbbb]" in hung.detail and "cccccccc" not in hung.detail


def test_a_run_that_started_before_the_machine_booted_ended_with_it_and_does_not_fail(tmp_path):
    """Found live on SQMC, 2026-12-10: seven runs were left "running" by the WSL restart of 2026-12-09 and kept the
    check red for two days, with nothing a repair could finish (run records are never edited)."""
    import sqlite3
    database, clock = tmp_path / "sssf.db", Clock(START + timedelta(hours=10))
    link = sqlite3.connect(database)
    link.execute("CREATE TABLE sessions (adw_id TEXT, adw_name TEXT, status TEXT, started_at TEXT)")
    link.executemany("INSERT INTO sessions VALUES (?,?,?,?)", [
        ("dddddddd", "adw_failure_triage", "running", (START - timedelta(hours=20)).isoformat()),
        ("eeeeeeee", "adw_op_execute_task", "running", (START - timedelta(hours=1)).isoformat())])
    link.commit(); link.close()
    assert not StalledAdwProbe(database, clock, booted=lambda: None).look(check("stalled-adw", minutes=20)).ok
    said = StalledAdwProbe(database, clock, booted=lambda: START).look(check("stalled-adw", minutes=20))
    assert said.ok and "2 record(s) of runs ended by the restart" in said.detail
    link = sqlite3.connect(database)
    link.execute("INSERT INTO sessions VALUES ('ffffffff','adw_cashy_status','running',?)",
                 ((START + timedelta(hours=9)).isoformat(),))
    link.commit(); link.close()
    hung = StalledAdwProbe(database, clock, booted=lambda: START).look(check("stalled-adw", minutes=20))
    assert not hung.ok and "adw_cashy_status [ffffffff] running 1 h" in hung.detail


def test_boot_time_reads_this_machine():
    booted = self_probes.boot_time()
    assert booted is None or booted < datetime.now(timezone.utc)
