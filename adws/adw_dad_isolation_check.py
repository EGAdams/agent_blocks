#!/usr/bin/env python3
"""ADW: verify Dad's service isolation from his existing Ubuntu account, read-only."""
import socket
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dad_home.adw import run_steps
from dad_home.isolation_check import IsolationCheck, UrlStatusProbe


def build_check():
    private = {
        'SQMC notes IPv4': 'http://100.102.209.100:8765/api/notes',
        'SQMC notes IPv6': 'http://[fd7a:115c:a1e0::d732:d165]:8765/api/notes',
        'SQMC notes Windows': 'http://100.118.122.75:8765/api/notes',
        'SQMC notes LAN': 'http://10.0.0.7:8765/api/notes',
        'SQMC notes HTTPS': 'https://desktop-2obsqmc.tailb8fc54.ts.net/api/notes',
        'SQMC terminal': 'https://desktop-2obsqmc.tailb8fc54.ts.net/api/terminal',
        'SQMC logs': 'https://desktop-2obsqmc.tailb8fc54.ts.net/api/live-activity',
        'SQMC documentation': 'https://desktop-2obsqmc.tailb8fc54.ts.net/agent-block/',
        'BATI dashboard proxy': 'http://100.80.49.10:8765/api/notes',
        'R46 recovery status': 'http://100.72.34.38:8795/v1/status',
    }
    for host in ('100.80.49.10', '100.96.120.127', '100.69.80.89'):
        for port, path in ((5001, '/health'), (8283, '/v1/agents'), (8285, '/'), (8799, '/health')):
            private[f'{host}:{port}'] = f'http://{host}:{port}{path}'
    own = {'Dad Notes page': 'https://dadscomputer.tailb8fc54.ts.net/',
           'Dad Notes store': 'https://dadscomputer.tailb8fc54.ts.net/dad/api/notes'}
    return IsolationCheck(UrlStatusProbe(), private, own)


if __name__ == '__main__':
    if socket.gethostname().lower() != 'dadscomputer':
        raise SystemExit('Run this acceptance ADW on dadscomputer, where access must be denied.')
    answer = run_steps(build_check().steps(), {})
    print(answer.model_dump_json(), flush=True)
    raise SystemExit(0 if answer.ok else 1)
