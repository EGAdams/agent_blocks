"""The read-only pages: Worker Q, SSH Connections and PC Monitor. One strategy each; none writes anything."""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

from .interfaces import ICommandRunner
from .models import Gauge, MonitorData, PageData, Table
from .system import now


class WorkerQueueSource:
    """Tasks waiting in this computer's own file queues. Only names, senders and times: never a task's text."""
    name = "queue"
    STATES = {"new": "queued", "in_process": "running", "inbox": "queued", "outbox": "waiting to be sent",
              "failed": "failed", "undelivered": "undelivered"}

    def __init__(self, post_office: Path, handoffs: Path) -> None:
        self._post_office, self._handoffs = post_office, handoffs

    def read(self) -> PageData:
        waiting, failed = [], []
        for queue, root in (("Post office", self._post_office / "mailboxes"), ("Supervisor handoffs", self._handoffs)):
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                state = self.STATES.get(path.parent.name)
                if not path.is_file() or state is None or path.name.startswith("."):
                    continue
                owner = path.relative_to(root).parts[0]
                if state == "queued" and path.stem.endswith("_reply"):
                    state = "unread reply"          # an answer nobody has read, not work waiting to be done
                row = [queue, "" if owner == path.parent.name else owner, state, path.stem,
                       time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime))]
                (failed if state in ("failed", "undelivered") else waiting).append(row)
        columns = ["Queue", "Agent", "State", "Task", "Since"]
        return PageData(taken_at=now(),
                        notice="These are this computer's own queues. Tasks still waiting at the Bridge gateway are "
                               "not visible from here.",
                        tables=[Table(title="Queued and running", columns=columns, rows=waiting,
                                      empty="No tasks are queued.", expandable=True),
                                Table(title="Failed (history)", columns=columns, rows=failed[-50:],
                                      empty="No failed tasks.", expandable=True)])


class SshConnectionsSource:
    name = "ssh"

    def __init__(self, runner: ICommandRunner, ssh_config: Path) -> None:
        self._runner, self._config = runner, ssh_config

    def read(self) -> PageData:
        code, out = self._runner.run(["ss", "-Htn", "state", "established"])
        listen_code, listening = self._runner.run(["ss", "-Hltn"])
        rows = []
        for line in out.splitlines() if code == 0 else []:
            parts = line.split()
            if len(parts) < 4:
                continue
            local, peer = parts[2], parts[3]
            if local.endswith(":22"):
                rows.append(["Incoming", peer.rsplit(":", 1)[0], local])
            elif peer.endswith(":22"):
                rows.append(["Outgoing", peer, local])
        who_code, who = self._runner.run(["who"])
        sessions = [[p[0], p[1], " ".join(p[2:])] for p in (l.split() for l in who.splitlines()) if len(p) > 2] \
            if who_code == 0 else []
        servers = [[l.split()[3]] for l in listening.splitlines()
                   if listen_code == 0 and len(l.split()) > 3 and l.split()[3].endswith(":22")]
        return PageData(taken_at=now(), notice="" if code == 0 else "Could not read the connection list.",
                        tables=[Table(title="Open SSH connections", columns=["Direction", "Other end", "This computer"],
                                      rows=rows, empty="No SSH connections are open."),
                                Table(title="Logged-in sessions", columns=["User", "Terminal", "Since / from"],
                                      rows=sessions, empty="Nobody has a login terminal open."),
                                Table(title="SSH server listening on", columns=["Address"], rows=servers,
                                      empty="No SSH server is listening."),
                                Table(title="Saved hosts (~/.ssh/config)", columns=["Name", "Address"],
                                      rows=self._saved(), empty="No saved hosts.")])

    def _saved(self) -> list[list[str]]:
        try:
            text = self._config.read_text(encoding="utf-8")
        except OSError:
            return []
        hosts: list[list[str]] = []
        for line in text.splitlines():
            match = re.match(r"\s*(Host|HostName)\s+(.+)", line, re.IGNORECASE)
            if not match:
                continue
            if match[1].lower() == "host":
                hosts.append([match[2].strip(), ""])
            elif hosts:
                hosts[-1][1] = match[2].strip()
        return hosts


def _size(value: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


class PcMonitorSource:
    """RAM, disk, CPU and network, read from /proc. CPU and traffic are measured over one short sample."""
    name = "monitor"

    def __init__(self, proc: Path = Path("/proc"), disk: str = "/", sample_seconds: float = 0.5) -> None:
        self._proc, self._disk, self._sample = proc, disk, sample_seconds

    def read(self) -> MonitorData:
        cpu_a, net_a = self._cpu(), self._net()
        time.sleep(self._sample)
        cpu_b, net_b = self._cpu(), self._net()
        total, idle = cpu_b[0] - cpu_a[0], cpu_b[1] - cpu_a[1]
        busy = 100.0 * (total - idle) / total if total > 0 else 0.0
        memory = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in (self._proc / "meminfo").read_text().splitlines()}
        used = memory["MemTotal"] - memory["MemAvailable"]
        fs = os.statvfs(self._disk)
        free, size = fs.f_bavail * fs.f_frsize, fs.f_blocks * fs.f_frsize
        taken = size - fs.f_bfree * fs.f_frsize
        rate = max(self._sample, 0.001)
        rows = [[name, _size((rx - net_a.get(name, (rx, tx))[0]) / rate) + "/s",
                 _size((tx - net_a.get(name, (rx, tx))[1]) / rate) + "/s", _size(rx), _size(tx)]
                for name, (rx, tx) in sorted(net_b.items()) if name != "lo"]
        return MonitorData(
            taken_at=now(),
            gauges=[Gauge(name="CPU", percent=round(min(max(busy, 0), 100), 1), detail=f"{os.cpu_count()} cores"),
                    Gauge(name="RAM", percent=round(100 * used / memory["MemTotal"], 1),
                          detail=f"{_size(used)} of {_size(memory['MemTotal'])} used"),
                    Gauge(name="Hard drive", percent=round(100 * taken / (taken + free), 1),
                          detail=f"{_size(free)} free of {_size(size)}")],
            network=Table(title="Network traffic", rows=rows,
                          columns=["Interface", "Receiving", "Sending", "Received since boot", "Sent since boot"]))

    def _cpu(self) -> tuple[int, int]:
        values = [int(v) for v in (self._proc / "stat").read_text().splitlines()[0].split()[1:9]]
        return sum(values), values[3] + values[4]

    def _net(self) -> dict[str, tuple[int, int]]:
        out = {}
        for line in (self._proc / "net/dev").read_text().splitlines()[2:]:
            name, _, rest = line.partition(":")
            fields = rest.split()
            out[name.strip()] = (int(fields[0]), int(fields[8]))
        return out
