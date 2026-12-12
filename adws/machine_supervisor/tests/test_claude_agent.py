"""The Claude supervisor shows its steps while it runs. Offline: a fake `claude` speaking stream-json."""
import json
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

from machine_supervisor.adapters.agent import ClaudeCli
from machine_supervisor.adapters.usage_limit import ClaudeUsageLimit
from machine_supervisor.guards import bash_guard
from machine_supervisor.models import Machine, Policy

GUARD = Path(bash_guard.__file__)
FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
here = os.path.dirname(os.path.abspath(sys.argv[0]))
open(os.path.join(here, "argv.json"), "w").write(json.dumps(sys.argv[1:]))
sys.stdin.read()
mode = open(os.path.join(here, "mode")).read() if os.path.exists(os.path.join(here, "mode")) else "ok"
def say(**event):
    print(json.dumps(event), flush=True)
if mode == "dead":
    sys.stderr.write("claude: not signed in\n")
    sys.exit(1)
say(type="system", subtype="init", model="claude-x")
say(type="assistant", message={"content": [{"type": "thinking", "thinking": "private"},
    {"type": "tool_use", "name": "Bash", "input": {"command": "uptime"}},
    {"type": "tool_use", "name": "Read", "input": {"file_path": "/etc/hostname"}}]})
for _ in range(100):                      # the run does not end until the test has seen the command
    if os.path.exists(os.path.join(here, "seen")):
        break
    time.sleep(0.05)
else:
    sys.exit(9)
say(type="user", message={"content": [{"type": "tool_result", "content": "up 1 day"}]})
if mode == "limit":
    say(type="result", is_error=True, result="You've hit your 5-hour limit · resets 3:50pm (America/New_York)")
    sys.exit(1)
say(type="result", is_error=False, total_cost_usd=0.25, result='{"diagnosis": "ok", "believes_fixed": true, "actions": [], "needs": ""}')
'''


class Seen:
    adw_id = ""

    def __init__(self, here: Path) -> None:
        self.steps, self.here = [], here

    def step(self, task, phase, message) -> None:
        self.steps.append((task, phase, message))
        if phase == "command":
            (self.here / "seen").write_text("")


def cli(tmp: Path) -> tuple[ClaudeCli, Seen]:
    fake = tmp / "claude"
    fake.write_text(FAKE)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    machine = Machine(name="SQMC", hostname="h", ssh={"host": "h"}, python=sys.executable, repo="/r",
                      claude=str(fake))
    sink = Seen(tmp)
    return ClaudeCli(machine, Policy(), GUARD, sink), sink


def test_tool_calls_are_shown_while_claude_is_still_running(tmp_path):
    agent, sink = cli(tmp_path)
    report = agent.report("todo", "x", "rules", task="t-1")
    assert report.reached and report.diagnosis == "ok" and report.cost_usd == 0.25 and not report.error
    assert ("t-1", "command", "$ uptime") in sink.steps and ("t-1", "result", "up 1 day") in sink.steps
    assert any(p == "tool" and m.startswith("Read ") for _, p, m in sink.steps)
    assert sink.steps[0][1] == "started" and sink.steps[-1][1] == "finished"
    assert not any("private" in m for _, _, m in sink.steps)
    argv = json.loads((tmp_path / "argv.json").read_text())
    assert argv[argv.index("--output-format") + 1] == "stream-json" and "--verbose" in argv and "--settings" in argv


def test_a_repair_is_shown_under_its_incident_id(tmp_path):
    agent, sink = cli(tmp_path)
    agent.report("first", "x", "r", incident="i-9")
    assert {task for task, _, _ in sink.steps} == {"i-9"}


def test_a_usage_limit_and_a_dead_cli_are_still_said(tmp_path):
    (tmp_path / "mode").write_text("limit")
    agent, _ = cli(tmp_path)
    report = agent.report("todo", "x", "r", task="t")
    assert ClaudeUsageLimit().until(report.error, datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc))
    (tmp_path / "mode").write_text("dead")
    dead = agent.report("todo", "x", "r", task="t")
    assert not dead.reached and "not signed in" in dead.error
