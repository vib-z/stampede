# stampede on Linux

stampede runs on Linux as on macOS: the same command, the same skills and both backends (the Herdr TUI and Herdr Core).
One thing differs: the event relay's timers run under systemd, or in one loop guarded by `flock`, instead of launchd (the macOS service manager).
This page says how to install on Linux, what we verified and how, and what we did not.

## What was verified

| platform | backend and versions | how | result | date |
|---|---|---|---|---|
| Ubuntu 24.04 arm64, a container under colima | install, `herdr-doctor`, the Herdr plugin, moshi-hook unpaired, the unit suite | [tests/evals/linux](../tests/evals/linux/README.md), cases I01 to I06 | after the fixes 6 of 6; before, I04 failed by construction (it runs this branch's unit suite against main's code) | 8 Nov 2026 |
| the same | a whole job on the real Herdr TUI 0.9.5 server | [tui_e2e.py](../tests/evals/live/tui_e2e.py), cases T01 to T10 | 10 of 10 pass, before and after the fixes | 8 Nov 2026 |
| the same | a whole job on the real Herdr Core 0.1.19 | [core_e2e.py](../tests/evals/live/core_e2e.py), cases C01 to C12 | before the fixes 11 of 12 (C08 failed: a phone question outlived `finish`); after 12 of 12 | 8 Nov 2026 |
| the same, rebuilt with Herdr Core 0.1.20 | the install cases, a whole job on the real Herdr TUI 0.9.5 and a whole job on the real Herdr Core 0.1.20 (a Codex lead, a person's draft holding a tell, a loss under keep and the Herdr app's labels among them) | I01 to I06, T01 to T10, and [core_e2e.py](../tests/evals/live/core_e2e.py) cases C01 to C16 and V03 | 6 of 6, 10 of 10 and 17 of 17 pass | 11 Nov 2026 |
| the same | the fixture evals, through the real `stampede` command against the fakes | [run.py](../tests/evals/run.py), 58 cases | before the fixes 40 pass, 16 fail, 1 blocked, 1 gap; after 56 pass, 0 fail, 1 blocked, 1 gap | 9 Nov 2026 |
| GitHub's `ubuntu-latest`, x86_64 | the unit suite, the relay samples, `install.sh`, Herdr 0.9.5 with `herdr-doctor`, the Herdr Core 0.1.20 smoke run, the fixture evals | [CI](../.github/workflows/ci.yml), every push and pull request | see the latest run | |

"Real" here means the real Ubuntu, Herdr server, panes, agent detection, plugin events, Herdr Core, moshi-hook binary, `install.sh`, relay scripts and `stampede` commands.
The agents and the bot are stand-ins: small programs that look to Herdr and Herdr Core exactly like Claude or Codex at their prompt (their screen, their status, their hook calls), and a webhook on 127.0.0.1.
A pass proves that Herdr, Herdr Core and stampede work together on Linux. It does not prove that a signed-in Claude or Codex does. The run records, with every command, expected and actual, are in [tests/evals/runs](../tests/evals/runs).

## Install on Linux

You need Python 3.9 or later, git, jq, curl, `flock` (util-linux) and `ps` (procps), plus Herdr or Herdr Core and Claude Code. On Ubuntu: `sudo apt-get install -y python3 git jq curl util-linux procps`.

```bash
git clone https://github.com/vib-z/stampede.git ~/stampede && cd ~/stampede
./install.sh                          # the skills, the commands in ~/.local/bin, and the event timers
export PATH="$HOME/.local/bin:$PATH"  # Ubuntu adds ~/.local/bin at login only if it existed then: add this to ~/.profile
herdr-doctor                          # checks the Herdr TUI and Herdr Core, whichever is installed; --tui or --core for one
```

Herdr and Herdr Core publish Linux builds for x86_64 and arm64: [Herdr](https://herdr.dev/docs/install/) (or the release binary from GitHub) and [Herdr Core](https://herdr.dev/core/) (`curl -fsSL https://releases.herdr.dev/core/install.sh | sh`).
Moshi's `moshi-hook` has Linux builds too (Homebrew on Linux, or the tarball its formula names).

## The event timers

The relay's timers run its two helpers on a schedule. When `systemctl --user` answers, `install.sh` enables two systemd user timers: `herdr-event-watchdog.timer` (every 5 minutes) and `herdr-events-flush.timer` (every 2 minutes).
Otherwise, when `flock` is installed, it starts one `herdr-event-supervise` loop held with `flock`. With neither, it skips the timers and says so. `herdr-doctor --relay` checks whichever this machine uses.

- systemd runs user timers only while your user manager runs. On a machine nobody logs in to, run `loginctl enable-linger $USER` once.
- The flock loop does not survive a reboot: run `install.sh` again after one.
- `--no-supervise` skips both. The installer also skips them when `HOME` is not the login home, so a throwaway home does not touch a real user manager. `--supervise` starts them anyway.
- The four unit files in `~/.config/systemd/user/` carry a `# stampede-unit` line.
  - An install without `--replace` rewrites every unit file in which the text `stampede-unit` appears anywhere. With `--replace`, a unit that is already right is left untouched (`ok <unit>`).
  - To keep your own version of one, make sure the text `stampede-unit` appears nowhere in the file, comments included. The installer then leaves it alone (`skip ... left as is`) and does not enable the timers.
  - Under `install.sh --replace`, an older marked unit that differs is first saved in that run's backup folder (`replaced ...`). A rollback leaves the unit files, and says so ([SETUP, Install](SETUP.md#install)).

## The Rex watcher

For [Rex](REX.md) jobs, `install.sh` also writes `herdr-event-rex.service` in `${XDG_CONFIG_HOME:-~/.config}/systemd/user/` (`Type=exec`, `Restart=always`, 15 s apart), enables it and restarts it, so it runs this checkout's code. The unit carries the Rex CLI the install found (`Environment="REX=<its full path>"`), the same one it saves as `REX` in the settings file (`${XDG_CONFIG_HOME:-~/.config}/stampede/config`): `REX` when set, else `rex` on `PATH`, `$REX_BIN_DIR/rex`, `~/.local/bin/rex`, `/usr/local/bin/rex` or `/usr/bin/rex` ([The Rex CLI](REX.md#the-rex-cli)). Run `install.sh` again after you change `REX`. It does all this only when:

- `systemctl --user` answers, and `HOME` is the login home (or `--supervise`);
- `~/.local/bin/herdr-event-rex` links to this checkout (`--replace` takes it over);
- after a reload, the user manager loads the unit from the file it wrote (else set `XDG_CONFIG_HOME` alike in your shell and the manager).

Otherwise it says why it skipped. A failed `systemctl` call or write stops the install, with the rollback line under `--replace`. A rollback disables the service if that run enabled it and it is enabled still, stops it unless it ran before that run, and says when it cannot tell.

- `stampede doctor --rex` checks it: `ok Rex watcher herdr-event-rex running (heartbeat 5s old)`, and a line per open Rex job. A masked service, or one disabled or not active, is a `PROBLEM` with its fix; a disabled one that runs is a `warn`, as is a watcher that runs but not as the service.
- Its log: `journalctl --user -u herdr-event-rex`. To stop it: `systemctl --user disable --now herdr-event-rex`.
- While another `herdr-event-rex` runs (one you started in a terminal), the service's copy exits at once and starts again every 15 s, and takes over once that one ends.
- `--no-supervise` skips it, and it needs the user manager running, as the timers do.

## What differs from macOS

| | macOS | Linux |
|---|---|---|
| relay timers | two launchd jobs you load ([watchdogs](../remote/watchdogs.md)) | systemd user timers, or the flock loop, started by `install.sh` |
| relay log | `~/Library/Logs/herdr-events.log` | `${XDG_STATE_HOME:-~/.local/state}/herdr-events.log` |
| de-dupe lock | `lockf` | `flock` |
| tools on a bare PATH (timers, the plugin hook) | `~/.local/bin`, `/opt/homebrew/bin` | `~/.local/bin`, `/usr/local/bin`, `/home/linuxbrew/.linuxbrew/bin` (both lists are searched on both) |
| who started a command (`approve-gate`) | `ps` | `ps` from procps; a command whose row, or an ancestor's, `ps` does not show is refused |

Herdr Core 0.1.17 and later start a terminal at once on a Linux machine without polkit (before, after 25 seconds); C12 measured the first status 0.1 s after start.

## Known gaps

- **systemd user timers** are not verified live: an unprivileged container has no user manager, so the live runs cover the flock loop only.
- **x86_64** runs only in CI (unit suite, install, doctor, the Core smoke run, the fixture evals); the live TUI and Core jobs ran on arm64.
- **No signed-in Claude or Codex** ran on Linux, no paired Moshi (only the unpaired `moshi-hook`, which makes `stampede ask` fail loudly), and no bot over SSH to a Linux machine.
- **`/proc` mounted with `hidepid`** hides other users' processes (root's `sshd`, say), so `approve-gate` cannot read its ancestry and refuses: a bot's yes over SSH does not work on such a host.
- **A Core-native job** (`stampede new --core`, new in 0.2.0) has run on Linux only as the native part of CI's Core smoke run, on Herdr Core 0.1.20 (`new --core`, a program helper, `tree`, `close`, `finish`). The full fleet test ([docs/RUNS.md](RUNS.md#core-native-sandbox-fleet-test-13-nov-2026)) ran on macOS only, and no Core-native job with real agents has run on Linux. The Herdr Core jobs above ran the earlier path, now `stampede new --core --relay`.
- **Other distributions** than Ubuntu 24.04 were not run. Herdr Core's own changelog covers RHEL, Rocky and AlmaLinux 8 and Ubuntu 22.04.
- **Panes of a reopened workspace sent no status events** to the Herdr plugin in the live TUI runs (the agents settled, the hook was not called), so a plain turn end there was never seen; the marker that keeps it on the machine was checked directly (T06, T07).
- **After a Herdr server restart** Herdr restores the job's workspace with plain shells. `reopen.sh` refuses while it is open and says so: close that workspace, then run `reopen.sh` again.

Run it yourself: `tests/evals/linux/run.sh` (needs Docker; [tests/evals/linux](../tests/evals/linux/README.md)).
