#!/usr/bin/env bash
[[ ${CLAUDE_CODE_REMOTE:-} == true ]] || exit 0
cd -- "${CLAUDE_PROJECT_DIR:?}" || exit 1

exec python3 -I -c '
import hashlib, json, os, signal, subprocess, sys, tempfile
from pathlib import Path

event = json.load(sys.stdin)
session = event.get("session_id")
active = event.get("stop_hook_active")
if not isinstance(session, str) or not session or not isinstance(active, bool):
    sys.exit(0)

key = hashlib.sha256(os.fsencode(os.getcwd()) + b"\0" + session.encode()).hexdigest()
state = Path(tempfile.gettempdir()) / ("claude-stop-" + key)
state.mkdir(mode=0o700, exist_ok=True)
info = state.lstat()
if state.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
    sys.exit(0)

# A new user turn starts a new budget, even after the last turn hit the cap.
slots = [state / str(i) for i in range(3)]
if not active:
    for slot in slots:
        slot.unlink(missing_ok=True)
if all(slot.exists() for slot in slots):
    sys.exit(0)

with tempfile.TemporaryFile() as log:
    with subprocess.Popen(sys.argv[1:], stdin=subprocess.DEVNULL, stdout=log,
                          stderr=subprocess.STDOUT, start_new_session=True) as check:
        try:
            if check.wait(timeout=10) == 0:
                for slot in slots:
                    slot.unlink(missing_ok=True)
                state.rmdir()
                sys.exit(0)
            log.seek(max(0, log.tell() - 2048))
            error = log.read(2048).decode(errors="replace")
        except subprocess.TimeoutExpired:
            # The shape check invokes Git, which must stop with the runner.
            os.killpg(check.pid, signal.SIGKILL)
            error = "Timed out after 10 seconds"

for i, slot in enumerate(slots, 1):
    try:
        slot.touch(exist_ok=False)
    except FileExistsError:
        continue
    print("Check failed (repair %d/3):" % i, *sys.argv[1:], file=sys.stderr)
    print(error, file=sys.stderr)
    sys.exit(2)
' python3 -B tests/test_shape.py
