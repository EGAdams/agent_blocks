# R46 Terminal

Bridge agent `r46-terminal` lets EG run Rosemary46 (Mom's PC) hands-free through ChatGPT.

- **Access:** protected. Only `chatgpt-bridge` may submit. The gateway's `worker_pins` gives the workspace to R46's machine-lane worker, unit `agent-bridge-worker-machine`, and to no other worker.
- **Files:**
  - ADW: `adws/adw_r46_terminal.py`. It is started once per task, so a change to it needs no worker restart.
  - Single-purpose parts, in `adws/r46_terminal/`:
    - `commands.py`: one Strategy per command in a `Registry`, plus the `RootedPaths` capability policy.
    - `view.py`: the scroll and search controls.
    - `jobs.py`: job files and output pages.
    - `desktop.py`: desktop planning.
    - `zip_extract.py`: safe ZIP extraction.
  - Windows half: `adws/r46_desktop.ps1` and `adws/r46_terminal_foreground.ps1`.
  - Bridge policy: `lancedb_memory/agent_bridge_worker/r46_terminal_agent.py`.

## Request

Each request is a Bridge task with `workspace: "r46-terminal"`. The prompt is JSON: `{"machine":"R46","terminal":ACTION, ...}`.

- Read-only actions accept `inspect` or `implement`: `read`, `status`, view `capture`, and desktop `windows` and `screenshot`.
- Every other action needs `implement`; under `inspect` it is refused.
- The fields allowed for each action are fixed (`FIELDS` in the agent), and any other field is refused.

The whole grammar is in the registered description (`DESCRIPTION` in `r46_terminal_agent.py`), which ChatGPT reads with `list_available_agents`. Examples follow.

### Run a command

```
implement {"machine":"R46","terminal":"send","command":"tree -L 2 -d"}
```

- The reply carries `stdout`, `stderr`, `exit_status`, `state`, `cwd` (where the command ran), `session_cwd` (where the session is now), `adw_id` and `stdout_page`.
- `send` waits up to 8 s. If the command is still going it answers `state: running`; read it later.
- The send task's id is the job id.

### Read long output in pages

```
inspect {"machine":"R46","terminal":"read","job":"t_...","page":2,"page_size":500,"stream":"stdout"}
```

- `page_size` goes up to 2000 lines.
- Each page reports `pages`, `total_lines`, `total_bytes`, `has_more` and `output_limit_reached`, plus `complete` and a `more` hint.
- Nothing is cut silently.
- Output is kept in full up to 100 MB per job (`ulimit -f`).

### Control the screen

```
implement {"machine":"R46","terminal":"view","view":"page_up","count":1}
```

- **Views:**
  - `scroll_up` and `scroll_down` move by count lines.
  - `page_up` and `page_down` move by count pages.
  - `top`, `bottom`, `enter_scrollback`, `exit_scrollback`.
  - `search` takes `text`.
  - `clear`.
  - `show` takes `job`.
  - `capture` also works under inspect.
- These move what the visible Windows Terminal shows. They return the visible text plus `scroll_position`, `history_lines` and `in_scrollback`.

### Job control

- `status {job}`
- `interrupt {job}`: Ctrl-C. Without a job it stops the job on screen.
- `reconnect`: returns server pid, attached clients and windows.
- `foreground`: brings the terminal window to the front.

### Desktop

```
implement {"machine":"R46","terminal":"desktop","desktop":"open","path":"report.pdf"}
```

- **Window control:**
  - `windows`
  - `focus`, `maximize`, `minimize`, `restore` and `close`, each taking `target`: title text, a process name, or a handle.
  - `scroll_up`, `scroll_down`, `page_up`, `page_down`, `top` and `bottom` send keys to a target window.
- **Open things:**
  - `explorer` takes a path.
  - `open` takes a path to a document or image under the roots.
  - `open_url` takes http or https only.
  - `launch` takes `app`, one of: notepad, calculator, paint, file explorer, chrome, edge, word, excel, terminal, settings, photos.
- **Screenshot:**
  - `screenshot` returns `files[0].file_id`. ChatGPT views it with `browser_view_file`.
  - The gateway's `DownloadStore::downloadTask` publishes files for this one r46-terminal action and no other.

## Commands

There is no shell: one command per request, with no pipes, redirects, globs, `$()` or `;`.

| Command | Accepted |
|---|---|
| `pwd`, `cd [PATH]` | cd persists across requests and worker restarts (`~/.local/share/r46-terminal/cwd`) |
| `ls` | `-lahdtSrAF1`, clustered, `PATH...` |
| `tree` | `-L 1..8` (default 3), `-d -a -h -F --dirsfirst`, `-I NAME` |
| `find` | `-name/-iname/-path/-ipath P`, `-type f\|d\|l`, `-maxdepth/-mindepth N`; never `-exec`, `-delete` or `-fprint` |
| `grep`, `rg` | read-only; recursion skips hidden entries, AppData and credential-looking files |
| `cat`, `less`, `head`, `tail` | `less` pages through `read` pages and the view controls |
| `stat`, `file`, `wc`, `sha256sum`, `du`, `df` | `stat` takes `-L -t` only; `df` accepts any existing path, because it shows capacity only |
| `mkdir [-p]`, `cp [-r -p -v]`, `mv [-v]` | never overwrite: `--update=none`, plus a pre-check that refuses an existing destination |
| `unzip -l`, `zipinfo`, `unzip ZIP [-d DIR]` | extraction through `zip_extract.py`: never overwrites; skips entries that leave the destination, symlinks and special files |
| fixed | `hostname`, `whoami`, `date`, `tmux list-sessions`, `sleep 30`, `sleep 120`, `scala cabinet`, `scala solicitation` |

## Permissions: one capability policy

Every path is resolved, with symlinks followed, and must lie under `/home/adamsl` or `/mnt/c/Users/rbarn`. Each path is checked for its purpose:

- **LIST** shows names only and is allowed anywhere under the roots.
- **READ** and **WRITE** refuse hidden entries (`.ssh`, `.config`, ...), `AppData`, and credential-looking names (`*token*`, `*secret*`, `*passw*`, `*.key`, `*.pem`, `*.env`, `id_rsa*`, `cookies*`, `login data*`, ...).
- **WRITE** never targets a root itself.
- There is no `rm`, no shell, no sudo, and nothing outside the roots.

Inside this policy, an authorized request needs no further approval. Outside it, the request is refused with a message that says what to change.

Desktop `close` sends WM_CLOSE, so an application with unsaved work shows its own save prompt; nothing is ever killed.

## Visible terminal

Each job is a tmux window in `chatgpt-r46`, shown by the attached Windows Terminal. A window starts with `[cwd] $ command`, followed by stdout, then stderr.

- Job files live in `~/.local/share/r46-terminal/jobs/<job>/`: `meta.json`, `stdout`, `stderr` and `exit`.
- Screenshots live in `~/.local/share/r46-terminal/screens/`, with the folder at 0700 and files at 0600.
- Dead task windows beyond the newest 60 are closed.
- A worker restart (KillMode=process) leaves the tmux server and its jobs running.

## Object Debugger

Each request is traced in three places:

- **The worker's run:** `bridge.task_run`, its `adw.phase` objects, and `agent.r46_terminal`.
- **The terminal ADW's own run, in `adws/adw_data/object_trace.db` under the Bridge task id:** `adw.run:<adw_id>`, `adw.phase:<adw_id>:<action>`, and `r46.terminal_action:<adw_id>`, which succeeds or fails with the refusal message.
- **The post-office event log:** `command`, `result` and `finished` (or `error`) steps under agent `r46-terminal`.

## Registered description

`DESCRIPTION` in `r46_terminal_agent.py` is the gateway registry text. The registry is the host's `~/agent_bridge_data/bridge.php`; back it up, edit only this entry, then re-seed it with `php ~/agent_bridge/gateway/bin/migrate.php ~/agent_bridge_data/bridge.php`.

## Not offered, on purpose

- **Chrome page navigation:** Browser Control runs on SQMC's worker. On R46 use `open_url`, or `launch chrome`. EG's everyday Chrome on R46 belongs to Cashy's bank session (`adws/chrome_relay/`), so this agent never drives it.
- **Deleting files, `rm`, shell syntax, sudo, and anything outside the two roots.**
- **Reading or copying hidden, AppData or credential-looking files.**
- **Keystrokes or clicks inside other applications,** beyond the six scroll keys.
- **Screenshots show whatever is on screen,** including tab titles such as a bank login. They reach only EG's own ChatGPT, through EG's gateway account.

## Live verification, 2026-12-02 (as `chatgpt-bridge`, over the live gateway)

- **reconnect:** `t_94d33e861af0de00176daf24` (adw `af23a653`).
- **cd persistence:** `t_70e506d86172ec854f77bc68`, then pwd `t_4c6357b6fea21de00e4d268d`.
- **tree and visible scrolling:** tree `t_873b71e66867e6dbcd0ade43`. scroll_up moved to position 10, page_up to 51, and top to 87/87. A screenshot (`f_9a71bfc379bd817343adb276`, viewed through MCP `browser_view_file`) shows the window at `[87/87]`.
- **search and exit_scrollback:** search `t_1229632f35f9098cc6ba03fd`; exit_scrollback back to 0, `t_4450980129fce154197b1a2d`.
- **Long output:** `find` printed 806 lines in 5 pages (`t_e2ea7456a02a5e7c1c4b6a9a`), with `complete: false` and a `more` hint. Page 5 and `page_size` 2000 came back `complete: true`.
- **Worker restart:** tmux pid 428025 unchanged. The old job's page 3 was read after the restart (`t_c0c9215015d733e4ab42b42d`), and the cwd held.
- **Temp write tests:**
  - unzip extracted 2 files and refused the `../escape.txt` entry (`t_fc68a7bf0b84fa0a4349ef37`).
  - A cp onto an existing file was refused (`t_4a626d071ed81cc1cf36dd12`).
  - mv, sha256sum, head, wc, file, rg, grep, du, df and ls all worked.
- **Refused:** `/etc/shadow`, `~/.ssh/id_rsa`, the worker token, `rg` in `.config`, `rm`, `find -delete`, mv onto a root, cp to `/etc`, `bash`, and two implement-only actions sent under `inspect`.
- **Desktop:** explorer, open (a document opened in Notepad), windows, maximize, minimize, restore, page_down, close (Explorer), focus and foreground. open `/etc/hosts`, launch `cmd` and a `file://` URL were refused.
- **Interrupt:** `sleep 120` stopped (`t_d9f9c5238f892dc0b984018a`). clear: `t_cffb95d181cd3820910a242a`.
- **Trace:** `r46.terminal_action:f5f7307f` succeeded and `r46.terminal_action:eb73c5fa` failed with its refusal, both linked to their Bridge tasks.

## Tests

- `cd adws && ../lancedb_memory/.venv/bin/python -m pytest -q r46_terminal/tests`
- `cd lancedb_memory && .venv/bin/python -m pytest -q agent_bridge_worker/tests/test_r46_terminal_agent.py`
- Gateway: `php tests/run_tests.php`, which includes `tests/r46_terminal_tests.php`. Run it on SQMC or the host, because PHP is not installed on R46.
