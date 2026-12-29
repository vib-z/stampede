"""One stampede job per client and backend, against the repo's fakes, for tests/test_clients.py.

A Job is one client driving one job in a scratch folder of its own, on one backend: the Herdr TUI (`tui`), Herdr Core's
relay path (`core`, new --core --relay), a Core-native job (`native`, new --core) or Rex (`rex`, new --rex). play() runs the
steps behind the outcomes O2 to O9 once, in order, through the real `stampede` command, and keeps what each command
did in `steps`; test_clients.py asserts them. The client's commands run with its environment and process tree: inside
Herdr (the pane's ids), outside it (an app's command: no Herdr ids, no Herdr process above it), over ssh (the same,
under a process named sshd), or in a Rex pane (REX_BLOCK, under a process named rex). The lead's commands run with the
lead's own environment. Nothing touches a real Herdr, Herdr Core, Rex or agent CLI: the fake Herdr of
test_herdr_reopen_snapshot through HERDR and PATH, tests/fake_hc.py through HC, and tests/fake_rex.py as a real Rex CLI
is found (docs/REX.md#the-rex-cli), never a real one: in a Rex pane (a chat in Rex, a Rex job's lead) its folder is
REX_BIN_DIR and first on PATH, and every other client's settings file holds the REX line install.sh saves, with no REX in
the environment.
tests/test_json.py plays the same steps plain and with --json.
"""
from datetime import datetime
import json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from events_log import events_log
from test_core import CoreCase, FAKE_HC, SHA
from test_fleet_job import empty_screen, valid_brief
from test_herdr_reopen_snapshot import FAKE_HERDR, pane, rect

HERDR = FAKE_HERDR.replace("print(json.dumps({'result': r}))", "print(r if key == 'agent read' else json.dumps({'result': r}))")
assert HERDR != FAKE_HERDR   # Herdr prints a screen as text, never as JSON

STAMPEDE = ROOT / 'scripts/stampede'
FAKE_REX = ROOT / 'tests/fake_rex.py'
CODEX_EMPTY = '\u203a Ask Codex to do anything\n\n  ? for shortcuts'  # an idle Codex at an empty prompt, as Rex captures it
CARD = 'Which db?\nEnter to select'  # a Claude question card on screen
BOT_SCRIPTS = ROOT / 'skills/grokbot-stampede/scripts'
OTHER_SHA = 'b' * 40
LEAD_MODEL = 'test-lead-model'  # FLEET_LEAD_MODEL, as a front door sets it
CODEX_LEAD_MODEL = 'gpt-6.3-astra'  # the built-in Codex lead, even when the front door sets a Claude model
QUESTION, ANSWER, GATE, SUMMARY = 'Keep hello in the repo root?', 'yes, the root', 'Merge PR #3 into main', 'hello written'
POST = 'PLAN READY: one worker writes hello'
# Fake phone: take a question's first option, but wait for the owner's tap on a gate.
ASK = '#!/bin/bash\nprintf "%s\\n" "$*" >> "$(dirname "$0")/asked"\nwhile [ $# -gt 0 ]; do\n' \
      '  [ "$1" = --option ] && { if [[ "$*" == *"--option yes --option no -- Gate "* ]]; then break; fi; echo "$2"; exit 0; }; shift\ndone\n' \
      'for _ in $(seq 600); do [ -e "$(dirname "$0")/yes" ] && { echo yes; exit 0; }; sleep 0.1; done\nexit 1\n'


# Moshi's own command, first on PATH, so a card meant for FLEET_ASK_CMD never reaches a real phone: it logs and fails
MOSHI = '#!/bin/bash\nprintf "%s\\n" "$*" >> "$(dirname "$0")/moshi"\nexit 3\n'


def detached(argv, env, host, under):
    """Run argv under a process named host whose parent is pid 1, as a command from an app or an ssh session runs:
    no Herdr pane or Herdr Core process above it, wherever the suite itself runs. Its files live in a folder under
    `under`. Exit 125 when it cannot show its parent is pid 1 (ps denied, say); on a timeout it and its children are
    stopped. Returns (code, stdout, stderr)."""
    box = Path(tempfile.mkdtemp(prefix='run-', dir=under))
    (box / host).symlink_to('/bin/bash')
    script = ('for _ in $(seq 250); do p=$(ps -o ppid= -p $$ 2>&1) || break; [ "${p// /}" = 1 ] && break; sleep 0.02; done; '
              'if [ "${p// /}" != 1 ]; then : >"$0.out"; echo "not detached: the parent of $$ is not pid 1 (ps: ${p:-no answer})" >"$0.err"; '
              'echo 125 >"$0.tmp"; mv "$0.tmp" "$0.code"; exit; fi; '
              '"$@" >"$0.out" 2>"$0.err" </dev/null; echo $? >"$0.tmp"; mv "$0.tmp" "$0.code"')
    try:
        pid = int(subprocess.run(['/bin/bash', '-c', '"$0" -c "$1" "${@:2}" >/dev/null 2>&1 & echo $!', str(box / host), script,
                                  str(box / 'run'), *argv], env=env, capture_output=True, text=True, check=True).stdout)
        deadline = time.time() + 60
        while not (box / 'run.code').exists():
            if time.time() > deadline:
                reap(pid)
                return 124, '', f'{host}: {argv} did not end in 60 s, so it was stopped'
            time.sleep(0.02)
        return int((box / 'run.code').read_text()), (box / 'run.out').read_text(), (box / 'run.err').read_text()
    finally:
        shutil.rmtree(box, ignore_errors=True)


def reap(pid):
    """Stop a process and everything under it."""
    for child in subprocess.run(['pgrep', '-P', str(pid)], capture_output=True, text=True).stdout.split():
        reap(int(child))
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def check_process_tree(under):
    """The suite needs the process table: approve-gate decides by a command's ancestors, and a client outside Herdr runs
    detached from the suite's own. Raise at once, with the reason, where that cannot work (a sandbox that denies ps)."""
    try:
        ps = subprocess.run(['ps', '-axo', 'pid=,ppid=,comm='], capture_output=True, text=True)
    except OSError as error:  # a sandbox may deny running ps at all
        raise RuntimeError(f'the cross-client suite needs ps, which cannot run here: {error}') from None
    if ps.returncode:
        raise RuntimeError('the cross-client suite needs ps, which failed here: ' + (ps.stderr or ps.stdout).strip())
    code, _, err = detached(['true'], {'PATH': '/usr/bin:/bin'}, 'client', under)
    if code:
        raise RuntimeError('the cross-client suite cannot run a command detached from its own process tree: ' + err.strip())


class Job:
    """One client driving one job on one backend. CoreCase's fake-core helpers read self.core, so they work here too."""
    FIX = 'fix-label'
    ROOM = 'design-room'  # the clean-room worker every backend that takes one starts (start --clean-room)
    WS, NAME, LEAD = 'w9', 'xc', 'lead-xc'  # the fake Herdr's workspace; new --name xc makes the job xc and its lead (on every backend: <jobs root>/jobs/<date>-<bot or local>-xc)

    core_file, state, terminal, calls, labels, program, option = (CoreCase.core_file, CoreCase.state, CoreCase.terminal, CoreCase.calls,
                                                                  CoreCase.labels, CoreCase.program, CoreCase.option)

    def __init__(self, client, row, backend, root, workers, handed=(), lead=None, door=False):
        """row: the client's CLIENTS row; workers: WORKERS, the kinds each backend takes; handed: HANDED, the kinds a Core
        job hands to a Herdr TUI pane (--pane) rather than run in a Core terminal. The lead starts every kind of every
        backend, so a kind this backend does not take is refused; it tells the first kind here that is not Claude.
        lead: the --lead new passes (None: no flag, so the default Claude lead); a job with one plays only its start.
        door: a --front-door job, which plays only its outbox loop (play_door)."""
        self.client, self.row, self.backend, self.bot, self.lead_kind, self.door = client, row, backend, row.get('bot'), lead, door
        self.handed = handed if backend == 'core' else ()
        self.on_core, self.on_rex = backend in ('core', 'native'), backend == 'rex'
        self.kinds, self.takes = tuple(dict.fromkeys(k for kinds in workers.values() for k in kinds)), workers[backend]
        self.worker = 'build-' + next(k for k in self.takes if k != 'claude')  # prompted, where a Claude agent reads its inbox
        self.root = root / (f'{client}-{backend}' + (f'-{lead}-lead' if lead else '') + ('-door' if door else ''))
        self.repo, self.core, self.herdr, self.rex = self.root / 'code/repo', self.root / 'core', self.root / 'herdr', self.root / 'rex'
        self.home, self.events, self.queue = self.root / 'home', self.root / 'events', self.root / 'queue'
        self.bin = self.home / '.local/bin'
        self.jobs_root = self.root / 'herdr-jobs'
        self.room = self.root / 'code/rooms/a'  # under the trust root (FLEET_TRUST_ROOT), outside the repo
        self.fix = self.room.with_name('fix')
        self.fix_pane = f'{self.WS}:p{len(self.kinds) + 3}'
        self.room_pane = f'{self.WS}:p{len(self.kinds) + 2}'
        self.job = self.jobs_root / 'jobs' / f'{datetime.now():%Y-%m-%d}-{self.bot or "local"}-{self.NAME}'
        self.steps, self.error = {}, ''
        for folder in (self.repo, self.core, self.herdr, self.bin, self.events, self.root / 'routes'):
            folder.mkdir(parents=True)
        for name, body in [('herdr', HERDR), ('ask', ASK), ('moshi-hook', MOSHI)] + [(k, '#!/bin/sh\nexit 0\n') for k in {'claude', self.lead_kind or 'claude', *self.kinds}]:
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)
        if self.bot:
            (self.root / 'routes' / self.bot).write_text('URL=http://127.0.0.1:9/never\n')  # queued only: no flusher here
        self.base = {'HOME': str(self.home), 'PATH': f'{self.bin}:{Path(sys.executable).parent}:/usr/bin:/bin',
                     'TMPDIR': tempfile.gettempdir(), 'HERDR': str(self.bin / 'herdr'), 'FAKE_DIR': str(self.herdr),
                     'HC': str(FAKE_HC), 'FAKE_HC': str(self.core), 'FAKE_REX': str(self.rex),
                     'HERDR_EVENTS_DIR': str(self.events),
                     'HERDR_EVENTS_HOME': str(self.queue), 'HERDR_EVENTS_ROUTES_DIR': str(self.root / 'routes'),
                     'FLEET_TRUST_ROOT': str(self.root / 'code'), 'FLEET_JOBS_ROOT': str(self.jobs_root), 'FLEET_ASK_CMD': str(self.bin / 'ask'),
                     'HERDR_EVENTS_MACHINE': 'test', 'STAMPEDE_NO_UPDATE_CHECK': '1',
                     'FLEET_LEAD_MODEL': LEAD_MODEL, 'FLEET_LEAD_EFFORT': 'low'}  # a front door's cheap lead
        rex_bin = self.root / 'rex-bin'   # the folder a Rex pane's REX_BIN_DIR names
        rex_bin.mkdir()
        (rex_bin / 'rex').symlink_to(FAKE_REX)
        self.rex_pane = {'REX_SERVER': 'unix:///fake/server.sock', 'REX_BIN_DIR': str(rex_bin),   # what Rex sets in its panes,
                         'PATH': f'{rex_bin}:' + self.base['PATH']}   # REX_BLOCK aside; the fake first on PATH beats a real rex
        if self.row['where'] != 'rex':   # a chat in Rex has no saved REX: its PATH finds the fake
            settings = self.home / '.config/stampede/config'
            settings.parent.mkdir(parents=True)
            settings.write_text(f"REX='{FAKE_REX}'  # the Rex CLI, saved by install.sh\n")
        self.fake_herdr()

    def fake_herdr(self):
        """The fake Herdr's answers: one workspace w9 whose panes hold the lead and the workers, idle at an empty prompt
        (the lead's own CLI's, so its reader lets its brief pointer in); each pane a Core job hands a worker to shows
        that worker as freshly started (named, no finished turn yet)."""
        repo, ws = str(self.repo), self.WS
        panes = [{**pane(f'{ws}:p{n}', f'{ws}:t{1 + (n > 1)}', name, repo, kind, 's-' + name), 'workspace_id': ws}
                 for n, (name, kind) in enumerate([(self.LEAD, self.lead_kind or 'claude')] + [('build-' + k, k) for k in self.kinds], 1)]
        layout = {f'{ws}:p1': [rect(f'{ws}:p1', 0, 0, 200, 40)],
                  f'{ws}:p2': [rect(f'{ws}:p{n}', 0, 13 * (n - 2), 200, 12) for n in range(2, 2 + len(self.kinds))]}
        if self.backend == 'tui':
            panes = [p for p in panes if p['label'] == self.LEAD or p['agent'] in self.takes]
            for p in panes:
                p['tab_id'] = f'{ws}:t1'
            # The last agent sees the tab before the next split. The lead sees the final grid at snapshot time.
            one, two, three, four = [p['pane_id'] for p in panes]
            left = rect(one, 0, 0, 100, 40)
            right = [rect(two, 100, 0, 100, 20), rect(three, 100, 20, 100, 20)]
            layout = {one: [rect(one, 0, 0, 100, 20), rect(four, 0, 20, 100, 20), *right],
                      two: [left, rect(two, 100, 0, 100, 40)], three: [left, *right]}
        (self.herdr / 'state.json').write_text(json.dumps({
            'pane get': {'pane': {**panes[0], 'foreground_cwd': repo}}, 'pane list': {'panes': panes},
            **{'pane get ' + p['pane_id']: {'pane': {**p, 'foreground_cwd': repo}} for p in panes},
            'agent wait': {'agent': {'agent_status': 'idle'}}, 'agent get': {'agent': {'agent_status': 'idle'}},
            'agent read': empty_screen(self.lead_kind) if self.lead_kind not in (None, 'claude') else '› Ask Codex to do anything',
            'agent prompt': {'type': 'agent_prompted'},
            'agent list': {'agents': [{'pane_id': p['pane_id'], 'name': p['label'], 'agent': p['agent']} for p in panes]},
            'pane get ' + self.fix_pane: {'pane': {**pane(self.fix_pane, f'{ws}:t2', '', str(self.fix)), 'foreground_cwd': str(self.fix)}},
            'pane get ' + self.room_pane: {'pane': {**pane(self.room_pane, f'{ws}:t2', '', str(self.room)), 'foreground_cwd': str(self.room)}},
            **{'agent get ' + p['pane_id']: {'agent': {'pane_id': p['pane_id'], 'name': p['label'], 'agent': p['agent'],
                                                       'agent_status': 'idle', 'focused': False, 'completion_seq': None}}
               for p in panes if p['agent'] in self.handed},
            'workspace list': {'workspaces': [{'workspace_id': ws, 'label': self.NAME}]},
            'tabs': {ws: [{'tab_id': f'{ws}:t1', 'label': 'lead'}, {'tab_id': f'{ws}:t2', 'label': 'build'}]},
            'layout': layout}))

    # environments
    def client_env(self, where=None):
        """The client's environment: where it runs (default: its own), and the bot that owns its jobs."""
        env = dict(self.base)
        where = where or self.row['where']
        if where == 'inside':
            env.update(HERDR_ENV='1', HERDR_PANE_ID=f'{self.WS}:p9', HERDR_TAB_ID=f'{self.WS}:t9', HERDR_WORKSPACE_ID=self.WS)
        elif where == 'core':  # a program in a Herdr Core terminal, hc exec included
            env.update(HC_TERMINAL_ID='t9', HC_TERMINAL_SOCKET=str(self.root / 't9.sock'), HC_SCOPE='t9')
        elif where == 'rex':  # a chat in a Rex pane of the owner's own session
            env.update(self.rex_pane, REX_BLOCK='block:00000000-0000-7000-8000-999999999999', TERM_PROGRAM='rex')
        if self.bot and (self.on_core or self.on_rex or self.row['owner_from'] == 'env'):
            env['HERDR_EVENTS_OWNER'] = self.bot  # on Core and Rex there is no workspace to tag
        return env

    def lead_env(self):
        """The lead's environment: its Herdr pane on the TUI; on Core what launch_env gives its terminal."""
        if self.backend == 'tui':
            env = {**self.base, 'HERDR_ENV': '1', 'HERDR_PANE_ID': f'{self.WS}:p1', 'HERDR_TAB_ID': f'{self.WS}:t1',
                   'HERDR_WORKSPACE_ID': self.WS}
            if (self.job / 'profile').exists():
                del env['HERDR_EVENTS_DIR']  # only the front door knew it before Herdr opened the lead's shell
                shell = next(c for c in self.herdr_calls() if c.startswith(('pane split ', 'tab create ')) and ' --env ' in c)
                env.update(part.split('=', 1) for part in shell.split(' --env ')[1:])
            return env
        owner = (self.job / 'owner').read_text().strip() if (self.job / 'owner').is_file() else ''
        mine = {'STAMPEDE_JOB_KEY': self.key, **({'HERDR_EVENTS_OWNER': owner} if owner else {})}
        if self.on_rex:
            return {**self.base, **mine, **self.rex_pane, 'REX_BLOCK': self.block_of(self.LEAD)}
        return {**self.base, **mine, 'HC_TERMINAL_ID': self.address(self.LEAD)}

    # running commands
    def run(self, step, argv, env, host=None, stdin=None):
        if host:
            result = detached([str(a) for a in argv], env, host, self.root)
        else:
            done = subprocess.run([str(a) for a in argv], env=env, input=stdin, capture_output=True, text=True, timeout=60)
            result = done.returncode, done.stdout, done.stderr
        self.steps[step] = result
        return result

    def front(self, step, *argv, where=None):
        """A command the client runs: stampede's, unless argv names another program."""
        where = where or self.row['where']
        argv = argv if str(argv[0]).startswith('/') or argv[0] in ('bash', 'herdr') else (STAMPEDE, *argv)
        return self.run(step, argv, self.client_env(where), {'outside': 'client', 'ssh': 'sshd', 'rex': 'rex'}.get(where))

    def lead(self, step, *argv):
        return self.run(step, (STAMPEDE, *argv), self.lead_env())

    def install(self):
        return self.front('install', 'bash', ROOT / 'install.sh', '--no-skills', '--no-supervise')

    # what the job left
    @property
    def key(self):
        """The job's workspace, or its Core or Rex key."""
        return (self.job / 'workspace').read_text().strip()

    def lead_brief(self):
        return (self.job / 'briefs' / (self.LEAD + '.md')).read_text()

    # the fake Rex
    def rex_state(self):
        path = self.rex / 'state.json'
        return json.loads(path.read_text()) if path.is_file() else {'sessions': {}, 'blocks': {}}

    def rex_shape(self, state):
        (self.rex / 'state.json').write_text(json.dumps(state))

    def rex_label(self):
        session = self.rex_block(self.LEAD)['session']
        return self.rex_state()['sessions'][session]['label']

    def block_of(self, agent):
        return json.loads((self.job / 'rex.json').read_text())['agents'][agent]['block']

    def worker_pointer(self, agent):
        return f'You are {agent} in a stampede fleet. Read {self.job / "briefs" / (agent + ".md")} and do everything it says.'

    def rex_block(self, agent, **change):
        """An agent's block in the fake Rex, changed first by change."""
        state, block = self.rex_state(), self.block_of(agent)
        if change:
            state['blocks'][block].update(change)
            self.rex_shape(state)
        return state['blocks'][block]

    def rex_calls(self):
        """Each call's argv after --autostart=false and the server it names (-S), if any."""
        return [row[2:] if row[:1] == ['-S'] else row for row in self.rex_argv()]

    def rex_argv(self):
        path = self.rex / 'calls'
        return [json.loads(row)[1:] for row in path.read_text().splitlines()] if path.is_file() else []

    def rex_server(self):
        """The Rex server the job runs on: the client's REX_SERVER (a chat in a Rex pane), else '' (this computer's own)."""
        return self.client_env().get('REX_SERVER', '')

    def address(self, agent):
        """An agent's Core address: core.json on the relay path; on a native job, the terminal Core labels with it, the
        live one first (O8 ends the helpers before O6 reads what was sent to them)."""
        if self.backend == 'native':
            mine = [(t.get('state') == 'live', i, a) for i, (a, t) in enumerate(self.state()['terminals'].items())
                    if (t.get('labels') or {}).get('stampede.agent') == agent]
            return max(mine)[2]
        return json.loads((self.job / 'core.json').read_text())[agent]['address']

    def sent(self, agent):
        """What hc send typed into an agent's terminal (the fake core's record)."""
        return self.state()['terminals'][self.address(agent)].get('sent', [])

    def inbox(self, agent=None):
        path = self.job / 'inbox' / ((agent or self.LEAD) + '.md')
        return path.read_text() if path.is_file() else ''

    def queued(self):
        """Every event queued for a bot: {route, payload}, oldest first."""
        return [json.loads(p.read_text()) for p in sorted((self.queue / 'queue').glob('*.json'))] if (self.queue / 'queue').is_dir() else []

    def relay_log(self):
        path = events_log(self.home)
        return path.read_text() if path.is_file() else ''

    def herdr_calls(self):
        path = self.herdr / 'calls'
        return path.read_text().splitlines() if path.is_file() else []

    def moshi(self):
        path = self.bin / 'moshi'
        return path.read_text() if path.is_file() else ''

    def asked(self):
        path = self.bin / 'asked'
        return path.read_text() if path.is_file() else ''

    def until(self, check, seconds=20):
        deadline = time.time() + seconds
        while not check() and time.time() < deadline:
            time.sleep(0.05)
        return check()

    # the job, step by step
    def play(self):
        try:
            for step in (self.start, self.workers, self.question, self.gate, self.tell, self.reopen, self.no_poll, self.finish):
                step()
        except Exception:
            self.error = traceback.format_exc()
        return self

    def plant_pstack(self):
        """pstack as its plugin is recorded for this job's lead CLI (tests/test_pstack.py covers every other way)."""
        if self.lead_kind == 'codex':
            self.codex_home = self.home / 'work codex'
            self.codex_home.mkdir(parents=True, exist_ok=True)
            (self.codex_home / 'config.toml').write_text('[plugins."pstack@pstack-claude"]\nenabled = true\n')
        else:
            (self.home / '.claude/plugins').mkdir(parents=True, exist_ok=True)
            (self.home / '.claude/plugins/installed_plugins.json').write_text(json.dumps(
                {'version': 2, 'plugins': {'pstack@pstack-claude': [{'scope': 'user', 'version': '0.9.159'}]}}))

    def opening(self):
        """Only O2's start, with --lead and --dashboard, on a machine that has pstack for that lead's CLI."""
        if self.lead_kind in ('claude', 'codex'):  # another kind leads on its CLI's own default model, which no list names
            self.base['FLEET_LEAD_ALLOW'] = f'{LEAD_MODEL},{CODEX_LEAD_MODEL}'
        self.plant_pstack()
        if self.lead_kind == 'codex':
            self.base['XDG_CONFIG_HOME'] = str(self.root / 'custom config')
            saved = self.home / '.config/stampede/config'
            if saved.is_file():  # the settings file moves with XDG_CONFIG_HOME, and its REX line with it
                (self.root / 'custom config/stampede').mkdir(parents=True)
                (self.root / 'custom config/stampede/config').write_text(saved.read_text())
        try:
            self.start(dashboard=True)
        except Exception:
            self.error = traceback.format_exc()
        return self

    def start(self, dashboard=False):
        """O2: the front door writes the ask and runs stampede new as its guide says."""
        request = f'Write hello-{self.client}-{self.backend}.txt with one worker.'
        if self.client == 'codex':
            ask = self.root / 'screen.stampede'
            ask.write_text('stampede screen brief v1\n' + json.dumps({
                'expected': request, 'frames': [{'ms': 250, 'width': 1, 'height': 1, 'rgb': 'CQgH'}]}))
        else:
            ask = self.root / 'ask.md'
            ask.write_text(request + '\n')
        lead = ('--lead', self.lead_kind) if self.lead_kind else ()
        lead += ('--front-door',) if self.door else ()
        if dashboard:
            lead += ('--dashboard', '--post-deploy-full-suite')
        if dashboard and self.lead_kind == 'codex':
            lead += ('--set', 'profile.codex=~/work codex')
        if self.on_rex:  # every client asks for Rex with --rex, and names the repo
            self.front('new', 'new', '--rex', '--file', ask, '--cwd', self.repo, '--name', self.NAME, *lead)
            return
        if self.on_core:  # every client asks for Herdr Core with --core: the default is the Herdr TUI
            relay = ('--relay',) if self.backend == 'core' else ()
            self.front('new', 'new', '--core', *relay, '--file', ask, '--cwd', self.repo, '--name', self.NAME, *lead)
            return
        if self.row['where'] == 'inside':  # a chat in a Herdr pane: the lead gets a lead tab in this workspace
            self.front('new', 'new', '--file', ask, '--name', self.NAME, *lead)
            return
        code, out, _ = self.front('workspace', 'herdr', 'workspace', 'create', '--cwd', self.repo, '--label', self.NAME, '--no-focus')
        root_pane = json.loads(out)['result']['root_pane']['pane_id'] if code == 0 else '-'
        if self.bot and self.row['owner_from'] == 'tag':  # grokbot-stampede Step 4: tag the workspace before agents start
            self.front('tag', BOT_SCRIPTS / 'herdr-events-owner', self.WS, self.bot)
        self.front('new', 'new', '--file', ask, '--pane', root_pane, '--name', self.NAME, *lead)

    def last_item(self):
        """The newest outbox item's number: the post whose plan the owner says yes to."""
        return max(p.stem for p in (self.job / 'outbox').glob('[0-9]*.md'))

    def heard(self):
        """What reached the lead: its inbox file, or on a native job what Core typed into its terminal."""
        return '\n'.join(self.sent(self.LEAD)) if self.backend == 'native' else self.inbox()

    def answer_line(self, n):
        """The command outbox item n says to run, as the front door runs it, without its no line."""
        item = (self.job / 'outbox' / f'{n:03d}.md').read_text()
        return shlex.split(item.split('Answer with: ', 1)[1].split('   (a no:', 1)[0])

    def play_door(self):
        """O10: a front door outside Herdr runs the job by its outbox, as skills/stampede's Relay says: stampede wait hands
        it each item, it runs each item's own answer and approve-gate line, and it approves the plan it was handed. Then
        wait sees the lead blocked, the done item and the lead gone. A --core --relay job refuses --front-door."""
        try:
            self.start()
            if self.backend == 'core':
                return self
            wait = lambda step: self.front(step, 'wait', self.job, '--timeout', '5')
            self.lead('ask', 'ask', self.job, QUESTION, '--option', ANSWER, '--option', 'no')
            wait('wait question')
            argv = self.answer_line(1)
            self.front('answer', *argv[1:-1], argv[-1].replace('<their words>', ANSWER))
            (self.job / 'plan.md').write_text('One worker writes hello.\n')
            self.lead('post', 'post', self.job, POST, '--file', self.job / 'plan.md')
            wait('wait plan')
            inside = 'core' if self.on_core else 'rex' if self.on_rex else 'inside'
            item = self.last_item()
            self.front('approve inside', 'approve', self.job, '--item', item, '--by', 'owner', where=inside)
            self.front('approve', 'approve', self.job, '--item', item, '--by', f"owner in {self.client} chat: 'yes'")
            out = self.lead('gate', 'ask', self.job, '--gate', '--kind', 'merge', '--sha', SHA, '--pr', '3', GATE)[1]
            self.ident = (re.findall(r'^GATE ([0-9a-f]{12}) ', out, re.M) or ['000000000000'])[0]
            wait('wait gate')
            argv = self.answer_line(3)
            by = argv[-1].replace('<chat>: <their exact words>', f"{self.client} chat: 'merge it'")
            self.lead('gate-ok before', 'gate-ok', self.job, self.ident, '--sha', SHA)
            self.front('approve-gate inside', *argv[1:-1], by, where=inside)
            self.front('approve-gate', *argv[1:-1], by)
            self.lead('gate-ok', 'gate-ok', self.job, self.ident, '--sha', SHA)
            self.blocked(True)
            wait('wait blocked')
            self.blocked(False)
            self.lead('finish', 'finish', self.job, SUMMARY)
            wait('wait done')
            self.gone()
            wait('wait gone')
        except Exception:
            self.error = traceback.format_exc()
        return self

    def blocked(self, on):
        """The lead held at a dialog: Core's blocked status on a native job, a question card in its pane on the TUI."""
        if self.backend == 'native':
            self.terminal(self.address(self.LEAD), status={'state': 'blocked', 'kind': 'permission'} if on else {'state': 'idle'},
                          screen='Allow this command?' if on else '\u203a ')
            return
        if self.on_rex:
            self.rex_block(self.LEAD, screen=CARD if on else '')
            return
        state = json.loads((self.herdr / 'state.json').read_text())
        state['agent read'] = 'Which db?\nEnter to select' if on else '\u203a Ask Codex to do anything'
        (self.herdr / 'state.json').write_text(json.dumps(state))

    def gone(self):
        """The lead ends: Core holds no live lead, or Herdr no longer has the agent."""
        if self.backend == 'native':
            return self.terminal(self.address(self.LEAD), state='finished', reason='killed', status=None)
        if self.on_rex:  # the lead's CLI ended and Rex closed its pane (a pane with no status is not gone)
            state = self.rex_state()
            del state['blocks'][self.block_of(self.LEAD)]
            return self.rex_shape(state)
        state = json.loads((self.herdr / 'state.json').read_text())
        state['agent get ' + self.LEAD] = {'error': 'agent_not_found'}
        (self.herdr / 'state.json').write_text(json.dumps(state))

    def workers(self):
        """O3: the lead starts one worker of every kind, each in its pane on the TUI; a kind this backend does not take is
        refused. On Core a handed kind is first started without --pane (refused), then handed to its pane. A native job
        hands nothing: a kind it does not take is refused with or without --pane, and any CLI runs as a program instead."""
        try:
            self.start_workers()
        finally:
            self.pressed = self.keys_pressed()

    def keys_pressed(self):
        """Every key pressed into an agent so far: Herdr's send-keys, Core's keys, Rex's send-key."""
        keys = [c for c in self.herdr_calls() if c.startswith('agent send-keys ')]
        if self.on_core:
            keys += [k for t in self.state()['terminals'].values() for k in t.get('keys', [])]
        if self.on_rex:
            keys += [k for b in self.rex_state()['blocks'].values() for k in b.get('keys', [])]
        return keys

    def start_workers(self):
        self.start_kinds()
        if self.backend == 'tui':  # on the TUI the room's pane already sits in it
            self.room.mkdir(parents=True)
        where = ('--pane', self.room_pane) if self.backend == 'tui' else ()
        self.lead('start room', 'start', self.job, self.ROOM, '--kind', 'claude', '--brief', valid_brief(self.job, self.ROOM),
                  '--clean-room', self.room, *where)

        (self.repo / 'label.txt').write_text('Order')
        if self.backend == 'tui':
            self.fix.mkdir(parents=True)
        where = ('--pane', self.fix_pane) if self.backend == 'tui' else ()
        self.lead('start fix', 'start', self.job, self.FIX, '--kind', 'claude', '--brief', valid_brief(self.job, self.FIX),
                  '--clean-room', self.fix, '--targeted-fix', 'label.txt', *where)

    def start_kinds(self):
        if self.backend == 'native':
            for n, kind in enumerate(self.kinds, 2):
                brief = valid_brief(self.job, 'build-' + kind)
                self.lead('start ' + kind, 'start', self.job, 'build-' + kind, '--kind', kind, '--brief', brief)
                if kind not in self.takes:
                    self.lead('start ' + kind + ' --pane', 'start', self.job, 'build-' + kind, '--kind', kind, '--brief', brief,
                              '--pane', f'{self.WS}:p{n}')
            self.lead('start program', 'start', self.job, 'watch-ci', '--', 'sleep', '60')
            return
        if self.on_rex:  # both workers share the lead tab
            for kind in self.kinds:
                self.lead('start ' + kind, 'start', self.job, 'build-' + kind, '--kind', kind, '--brief',
                          valid_brief(self.job, 'build-' + kind))
            return
        for n, kind in enumerate(self.kinds, 2):
            brief = valid_brief(self.job, 'build-' + kind)
            if self.backend == 'tui':
                where = ('--pane', f'{self.WS}:p{n - 1}')
            else:
                where = ('--pane', f'{self.WS}:p{n}') if kind in self.handed else ()
            if kind in self.handed:
                self.lead('start ' + kind + ' on core', 'start', self.job, 'build-' + kind, '--kind', kind, '--brief', brief)
            cap = ('--set', 'workers.max_effort=medium') if kind == 'cursor' else ()
            self.lead('start ' + kind, 'start', self.job, 'build-' + kind, '--kind', kind, '--brief', brief, *where, *cap)

    def question(self):
        """O4: the lead asks; the client's channel gets it; the client's answer reaches the lead. Then the lead posts."""
        self.lead('ask', 'ask', self.job, QUESTION, '--option', ANSWER, '--option', 'no')
        if self.on_rex and not self.bot:  # finding F19: a local Rex job has no phone, so ask refuses
            pass
        elif self.bot:
            event = next(q['payload'] for q in self.queued() if q['payload'].get('state') == 'question')
            answer = shlex.split(event['answer'])  # fleet-job tell <job> lead "ANSWER <id> <question>: <the owner's words>"
            self.front('answer', STAMPEDE, *answer[1:-1], answer[-1].replace("<the owner's words>", ANSWER))
        else:
            self.until(lambda: ANSWER in self.inbox())
        if not self.bot:
            self.lead('post', 'post', self.job, POST)  # O4 too: the outbox stays the record
            return
        (self.job / 'plan.md').write_text('One worker writes hello.\n')  # a bot hears the post, and approves only that plan
        self.lead('post', 'post', self.job, POST, '--file', self.job / 'plan.md')
        inside = 'core' if self.on_core else 'rex' if self.on_rex else 'inside'
        item = self.last_item()
        self.front('approve plan inside', 'approve', self.job, '--item', item, '--by', 'owner', where=inside)
        self.front('approve plan', 'approve', self.job, '--item', item, '--by', f"owner in {self.bot} chat: 'yes'")

    def gate(self):
        """O5: the lead asks a gate. Before the owner's yes, and after each approve-gate that must be refused, gate-ok
        refuses and no yes is recorded (`closed`); then the real yes, the bot's approve-gate over ssh or the tap on the
        phone card, opens it for that commit only."""
        out = self.lead('gate', 'ask', self.job, '--gate', '--kind', 'merge', '--sha', SHA, '--pr', '3',
                        '--tests', 'targeted-pass', GATE)[1]
        if self.on_rex and not self.bot:  # finding F19: no phone, so no gate is asked; the merge stays the owner's
            return
        self.ident = ident = (re.findall(r'^GATE ([0-9a-f]{12}) ', out, re.M) or ['000000000000'])[0]
        event = next((q['payload'] for q in self.queued() if q['payload'].get('gate') == ident), None)
        digest = ('--digest', shlex.split(event['approve'])[shlex.split(event['approve']).index('--digest') + 1]) \
            if event and '--digest' in event.get('approve', '') else ()  # the bot runs the event's own approve line
        approve = ('approve-gate', self.job, ident, *digest, '--by', f'owner in {self.bot or "local"} chat', '--sha')
        record = self.job / 'gates' / (ident + '.approved')
        self.closed = {}  # what ran -> (gate-ok's exit code right after it, whether a yes was recorded)

        def closed(after):
            self.closed[after] = self.lead('gate-ok after ' + after, 'gate-ok', self.job, ident, '--sha', SHA)[0], record.exists()
        closed('the ask')
        if self.on_core:
            for text in ('yes', 'approve', 'go ahead'):
                self.front('typed ' + text, 'tell', self.job, 'lead', text)
                closed('typed ' + text)
        refused = [('approve other commit', OTHER_SHA, None), ('approve inside Herdr', SHA, 'inside'),
                   ('approve in a Core terminal', SHA, 'core')] + ([('approve inside Rex', SHA, 'rex')] if self.on_rex else []) \
            + ([] if self.bot else [('approve', SHA, None)])
        for name, sha, where in refused:  # a local job's own approve-gate is refused too: its yes is the phone's
            self.front(name, *approve, sha, where=where)
            closed(name)
        if self.bot:
            self.front('approve', *approve, SHA)
        else:
            (self.bin / 'yes').touch()
            self.until(record.is_file)
        self.lead('gate-ok other commit', 'gate-ok', self.job, ident, '--sha', OTHER_SHA)
        self.lead('gate-ok', 'gate-ok', self.job, ident, '--sha', SHA)

    def tell(self):
        """O6: the client tells the lead (a Claude agent: its inbox) and an idle worker that is not Claude; on Core that
        worker again while it is working (refused) and once its turn is done (sent at once)."""
        self.front('tell lead', 'tell', self.job, 'lead', 'Use the repo root')
        if self.on_rex:  # herdr-send's rules: a line goes in only at an empty prompt, and counts once the status moves
            self.rex_block(self.worker, screen=CODEX_EMPTY)
            moved = lambda: self.rex_shape({**self.rex_state(), 'on_enter': {self.block_of(self.worker): [{'records': [{'state': 'working'}]}]}})
            moved()
        self.front('tell worker', 'tell', self.job, self.worker, 'Check the path')
        if self.backend == 'tui':  # the lead's own inbox can pass focus, but only with a readable prompt
            look = self.root / 'focused'
            look.mkdir()
            state = {'agent get': {'agent': {'agent': 'claude', 'focused': True, 'agent_status': 'idle'}}, 'agent read': ''}
            (look / 'state.json').write_text(json.dumps(state))
            self.run('focused inbox', [BOT_SCRIPTS / 'herdr-send', self.LEAD, 'Inbox line'],
                     dict(self.lead_env(), HERDR_SEND_PAST_FOCUS='1', FAKE_DIR=str(look)))
            self.focused_calls = (look / 'calls').read_text()
        if self.on_rex:
            self.rex_block(self.worker, records=[{'state': 'working'}])
            self.front('tell working worker', 'tell', self.job, self.worker, 'And the error path')
            self.rex_block(self.worker, records=[{'state': 'done', 'updated_at': 't1'}])
            state, block = self.rex_state(), self.rex_block(self.worker)
            session = state['sessions'][block['session']]
            was = session['active_window'], session['windows'][block['window']]['focused']
            session['active_window'], session['windows'][block['window']]['focused'] = block['window'], self.block_of(self.worker)
            self.rex_shape(state)  # the owner looks at the worker's pane
            self.front('tell focused worker', 'tell', self.job, self.worker, 'And the focus')
            state = self.rex_state()
            session['active_window'], session['windows'][block['window']]['focused'] = was
            state['sessions'][block['session']] = session
            self.rex_shape(state)
            moved()
            self.front('tell done worker', 'tell', self.job, self.worker, 'And the docs')
            return
        if self.on_core:
            for state, step, text in (('working', 'tell working worker', 'And the error path'),
                                      ('done', 'tell done worker', 'And the docs')):
                self.terminal(self.address(self.worker), status={'state': state})
                self.front(step, 'tell', self.job, self.worker, text)
            self.terminal(self.address(self.worker), status={'state': 'idle'})

    def reopen(self):
        """O8: reopen.sh on the live job; on the TUI the lead first writes the reopen record. Native also checks a policy refusal."""
        if self.on_rex:  # reopen is not built for Rex: refused, nothing opened
            self.before_reopen = len(self.rex_calls()), 0
            self.front('reopen', 'reopen', self.job)
            return
        if self.backend == 'tui':
            self.run('snapshot', (BOT_SCRIPTS / 'herdr-reopen-snapshot', self.WS, self.job), self.lead_env())
        self.before_reopen = len(self.calls('run')), len(self.herdr_calls())
        self.front('reopen', 'bash', self.job / 'reopen.sh')
        if self.backend == 'native':  # the helpers end (the lead lives): a reopen hands out no work by itself
            for agent in ('build-claude', 'build-codex', 'watch-ci'):
                self.terminal(self.address(agent), state='finished', reason='killed', status=None, signal=1)
            self.after_end = len(self.calls('run'))
            path = self.root / 'policy/stampede/config.toml'
            path.parent.mkdir(parents=True)
            path.write_text('[workers]\nforbid = ["claude-opus-5-5"]\n')
            xdg = self.base.get('XDG_CONFIG_HOME')
            self.base['XDG_CONFIG_HOME'] = str(path.parent.parent)
            try:
                self.front('reopen refused', 'bash', self.job / 'reopen.sh')
            finally:
                if xdg is None:
                    self.base.pop('XDG_CONFIG_HOME')
                else:
                    self.base['XDG_CONFIG_HOME'] = xdg
            self.after_refusal = len(self.calls('run'))
            self.front('reopen ended', 'bash', self.job / 'reopen.sh')

    def no_poll(self):
        """O9: while the job is open, the lead's plain turn end stays on the machine and its block reaches the job's bot,
        as the Herdr plugin (TUI), the job's follower (Core) or the Rex watcher (Rex, fleet-job _rex-event) posts them."""
        if self.on_rex:
            if not self.bot:
                return
            heard = lambda step, **event: self.run(step, ('/bin/bash', '-c', 'printf %s "$1" | "$2" _rex-event', 'sh', json.dumps(
                {'session': json.loads((self.job / 'rex.json').read_text())['session'], 'block': self.block_of(self.LEAD),
                 'at': time.time() - 60, **event}), STAMPEDE), self.base)
            self.queue_before = len(self.queued())
            heard('working', event='status', state='working')
            heard('turn end', event='status', state='done')
            heard('turn end notice', event='notice', state='done')  # what a bot hears of it, once it held: kept here
            hook = {**self.lead_env(), 'PATH': f'{BOT_SCRIPTS}:{self.base["PATH"]}'}  # the owner's Claude hook, in the lead's pane
            self.run('hook turn end', (BOT_SCRIPTS / 'herdr-event-claude-hook',), hook, stdin=json.dumps({'hook_event_name': 'Stop', 'session_id': 's-lead'}))
            self.queue_after_turn_end = len(self.queued())
            heard('blocked', event='status', state='blocked', kind='permission')
            heard('blocked notice', event='notice', state='blocked', kind='permission')
            return
        where = f'hc:{self.key}/{self.address(self.LEAD)}' if self.on_core else f'{self.WS}:p1'
        source, post = 'hc' if self.on_core else 'herdr', BOT_SCRIPTS / 'herdr-event-post'
        self.queue_before = len(self.queued())
        self.run('turn end', (post, f'source={source}', 'state=done', f'pane={where}'), self.base)
        self.queue_after_turn_end = len(self.queued())
        self.run('blocked', (post, f'source={source}', 'state=blocked', f'pane={where}'), self.base)

    def finish(self):
        """O7: the lead finishes the job twice; one done event, the marker is gone, and both dashboards read it done."""
        self.marker = self.events / 'jobs' / self.key
        self.marked = self.marker.read_text().strip() if self.marker.is_file() else None  # the job path, while open
        self.lead('finish', 'finish', self.job, SUMMARY)
        self.lead('finish again', 'finish', self.job, SUMMARY)
        self.run('dashboard', (STAMPEDE, 'dashboard', '--json'), self.base)  # the owner's view of every job, on this machine
        self.run('dashboard job', (STAMPEDE, 'dashboard', self.job, '--json'), self.base)  # and of this job alone
