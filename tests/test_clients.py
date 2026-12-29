"""The cross-client suite: stampede driven from every client it claims, with like-for-like outcomes (docs/CLIENTS.md).

CLIENTS is the one list the suite runs over, and WORKERS the one list of worker kinds. A front door added to the table in
docs/GUIDE.md, or a client added here, fails ClientsInSync until both docs/CLIENTS.md and this table name it. Outcomes plays
one job per client and backend against the repo's fakes (tests/clients_run.py) and asserts each outcome's command
contract, O1 to O9, as subtests named "<client>/<backend> <outcome>". A gap between clients is a finding: a test
marked as an expected failure, named after it. Stdlib only; nothing leaves the machine.
"""
import json, os, re, shutil, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
os.environ['STAMPEDE_NO_UPDATE_CHECK'] = '1'  # new checks for a newer release first: never from a test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

# name: its front-door row in docs/GUIDE.md (None: not a front door there yet), where it runs (inside Herdr, outside it, over ssh,
# or in a Rex pane),
# the backends it can start. A bot also names its slug (its route, and the owner of its jobs) and how it makes a TUI job
# its own: the workspace's owner tag (grokbot-stampede, Step 4) or HERDR_EVENTS_OWNER at new. On Core and Rex there is no
# workspace to tag, so every bot sets HERDR_EVENTS_OWNER there. The backends: tui (the Herdr TUI), core (Herdr Core's
# relay path, new --core --relay), native (a Core-native job, new --core: docs/CORE-NATIVE.md) and rex (Rex, new --rex:
# docs/REX.md).
CLIENTS = {
    'herdr-chat': {'door': 'a chat in Herdr', 'where': 'inside', 'backends': ('tui', 'core', 'native')},
    'rex-chat': {'door': 'a chat in Rex', 'where': 'rex', 'backends': ('rex',)},
    'claude-code': {'door': 'Claude desktop or the Claude app', 'where': 'outside', 'backends': ('tui', 'core', 'native', 'rex')},
    'codex': {'door': 'Codex desktop or the ChatGPT app', 'where': 'outside', 'backends': ('tui', 'core', 'native', 'rex')},
    'cursor': {'door': 'Cursor', 'where': 'outside', 'backends': ('tui', 'core', 'native')},
    'hermes': {'door': None, 'where': 'outside', 'backends': ('tui', 'core', 'native')},
    'grokbot': {'door': 'Grok Bot', 'where': 'ssh', 'backends': ('tui', 'core', 'native', 'rex'), 'bot': 'grokbot', 'owner_from': 'tag'},
    'other-bot': {'door': 'any other bot', 'where': 'ssh', 'backends': ('tui', 'core', 'native', 'rex'), 'bot': 'other-bot',
                  'owner_from': 'env'},
    'remote-computer': {'door': 'a whole remote computer', 'where': 'inside', 'backends': ('tui', 'core', 'native')},
}
# the one worker registry: what start takes on each backend. A Core relay job runs claude and codex in Core terminals and
# hands the HANDED kinds, which report no OSC 7501 status, to Herdr TUI panes (start --pane); without --pane it refuses
# them with UNHANDED. tests/test_mixed.py covers a handed agent's life after its start (the follower, tell, reopen, marks).
# A native job hands nothing: it refuses --pane with NATIVE_PANE, and runs any other CLI as a program (start -- <cli>).
# A Rex job opens a pane for claude and codex (start --tab), and refuses the rest.
WORKERS = {'tui': ('claude', 'codex', 'cursor'), 'core': ('claude', 'codex', 'cursor', 'hermes', 'kimi'), 'native': ('claude', 'codex'),
           'rex': ('claude', 'codex')}
HANDED = ('cursor', 'hermes', 'kimi')
# the leads new takes on each backend (--lead; none given is claude), and why a backend refuses one, before making anything.
# The Herdr TUI takes any agent Herdr starts, and Rex and a native job any agent whose CLI is on PATH: hermes stands for
# them all (a typed lead). Only the relay path, kept as it was until it is removed, takes Claude or Codex alone.
LEADS = {'tui': ('claude', 'codex', 'hermes'), 'core': ('claude', 'codex'), 'native': ('claude', 'codex', 'hermes'),
         'rex': ('claude', 'codex', 'hermes')}
LEAD_REFUSED = {'core': 'the lead of a --core --relay job runs on claude or codex, not hermes'}
KINDS = tuple(dict.fromkeys(kind for kinds in WORKERS.values() for kind in kinds))  # O3 starts each on every backend
REFUSED = {'tui': {kind: kind + ' runs only as a handed agent of a Herdr Core job' for kind in ('hermes', 'kimi')},
           'native': {kind: f'a native job starts claude or codex helpers; run {kind} as a program' for kind in HANDED},
           'rex': {kind: kind + ' is not built for Rex jobs yet: start claude or codex' for kind in HANDED}}
# why a backend that does not take a kind refuses it
ASKED_CORE = 'on Herdr Core (--core)'  # a native job's first line: every client asks for Herdr Core, never gets it by default
ROOM_REFUSED = {'core': 'a --core --relay job takes no clean room'}  # start --clean-room: a claude or codex worker elsewhere
UNHANDED = 'hand it to a Herdr TUI pane at its shell prompt with --pane'
NATIVE_PANE = 'a native job hands nothing to a Herdr TUI pane: run that CLI as a program'
OUTCOMES = {
    'O1': 'health', 'O2': 'start', 'O3': 'workers', 'O4': 'question and post', 'O5': 'gate',
    'O6': 'tell', 'O7': 'finish', 'O8': 'reopen-safe', 'O9': 'no-poll', 'O10': 'front door',
}
FRONT_DOOR_REFUSED = 'a --core --relay job has no front door'  # the relay path, frozen until v0.3.0 deletes it
NO_PHONE = 'a Rex job started locally has no phone yet'  # finding F19

from clients_run import ANSWER, BOT_SCRIPTS, FAKE_REX, GATE, LEAD_MODEL, OTHER_SHA, POST, QUESTION, SHA, STAMPEDE, SUMMARY, Job, check_process_tree  # noqa: E402  (after CLIENTS: it imports fleet_job)
from test_core import FAKE_HC  # noqa: E402
from test_fleet_job import fake_herdr, valid_brief  # noqa: E402
import test_doctor  # noqa: E402

SAY_SO = "an agent's own say-so never counts"


def table_rows(text, heading):
    """First cells of the first table under a heading, with bold and parentheses removed."""
    section = text.split('\n' + heading + '\n', 1)[1].split('\n## ', 1)[0]
    rows = [line for line in section.splitlines() if line.startswith('|')][2:]
    return [re.sub(r'\*\*|\s*\(.*?\)', '', row.split('|')[1]).strip() for row in rows]


class ClientsInSync(unittest.TestCase):
    def test_every_front_door_is_a_client(self):
        named = {c['door'] for c in CLIENTS.values()}
        for door in table_rows((ROOT / 'docs/GUIDE.md').read_text(), '## Front doors'):
            self.assertIn(door, named, f'docs/GUIDE.md front door {door!r} has no CLIENTS row in tests/test_clients.py')

    def test_every_client_has_a_docs_row(self):
        rows = table_rows((ROOT / 'docs/CLIENTS.md').read_text(), '## Clients')
        self.assertEqual(sorted(r.strip('`') for r in rows), sorted(CLIENTS))

    def test_every_outcome_is_documented(self):
        text = (ROOT / 'docs/CLIENTS.md').read_text()
        for oid, name in OUTCOMES.items():
            self.assertIn(f'**{oid} {name}**', text)

    def test_every_row_is_complete(self):
        for name, row in CLIENTS.items():
            self.assertIn(row['where'], ('inside', 'outside', 'ssh', 'rex'), name)
            self.assertTrue(set(row['backends']) <= set(WORKERS), name)
            self.assertTrue(row['backends'], f'{name}: no backend, so no job would test it')
            self.assertEqual(len(set(row['backends'])), len(row['backends']), f'{name}: a backend twice')
            self.assertEqual(row['where'] == 'ssh', bool(row.get('bot')), f'{name}: a client over ssh is a bot, and only it')
            if row.get('bot'):
                self.assertIn(row['owner_from'], ('tag', 'env'), name)

    def test_every_kind_a_backend_does_not_take_says_why(self):
        for backend, kinds in WORKERS.items():
            for kind in set(KINDS) - set(kinds):
                self.assertIn(kind, REFUSED.get(backend, {}), f'{backend} does not take {kind}: REFUSED needs the reason start gives')


class InstallPreflight(unittest.TestCase):
    def test_each_client_keeps_an_existing_command_and_names_the_preview(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            check_process_tree(root)
            for name, row in CLIENTS.items():
                with self.subTest(client=name):
                    job = Job(name, row, 'tui', root, WORKERS, HANDED)
                    command, ran = job.bin / 'stampede', job.home / 'command-was-run'
                    original = '#!/bin/bash\ntouch "' + str(ran) + '"\n'
                    command.write_text(original)
                    command.chmod(0o755)
                    code, out, err = job.install()
                    self.assertEqual(code, 0, out + err)
                    self.assertIn(f'install.sh: {command} kept its existing path', out)
                    self.assertIn('--dry-run --replace', out)
                    self.assertEqual(command.read_text(), original)
                    self.assertFalse(ran.exists())


class Outcomes(unittest.TestCase):
    """Every client, on every backend it claims, passes the command contract of O1 to O9 (O9 for bots) against the fakes.
    No agent runs: the agents' own work (plan.md, the worker's file, the commit) is for the live runs (docs/CLIENTS.md)."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.root, True)
        check_process_tree(cls.root)  # fails the class at once, with why, where ps is denied
        cls.doctor = test_doctor.Doctor('test_clean_core_is_read_only_and_never_calls_launchctl')
        cls.addClassCleanup(cls.doctor.doCleanups)
        cls.doctor.setUp()  # an installed scratch HOME with a fake herdr, launchctl and df
        cls.doctor.fake('claude', 'echo "2.1.312 (Claude Code)"')  # never a real agent CLI
        cls.doctor.fake('codex', 'echo "--no-daemon"')
        cls.jobs = [Job(name, row, backend, cls.root, WORKERS, HANDED) for name, row in CLIENTS.items() for backend in row['backends']]
        cls.leads = [Job(name, row, backend, cls.root, WORKERS, HANDED, lead=kind) for name, row in CLIENTS.items()
                     for backend in row['backends'] for kind in ('claude', 'codex', 'hermes')]  # a refused kind must be refused
        cls.doors = [Job(name, row, backend, cls.root, WORKERS, HANDED, door=True) for name, row in CLIENTS.items()
                     if row['where'] == 'outside' for backend in row['backends']]  # a chat outside Herdr: --front-door
        with ThreadPoolExecutor(8) as pool:  # each job has its own folders, fakes and environment
            cls.health = dict(zip([(j.client, j.backend) for j in cls.jobs], pool.map(cls.health_check, cls.jobs)))
            flags = ('tui', 'tui-bot', 'core', 'rex')
            cls.reference = dict(zip(flags, pool.map(lambda f: cls.run_doctor(f, {}), flags)))
            list(pool.map(Job.play, cls.jobs))
            list(pool.map(Job.opening, cls.leads))
            list(pool.map(Job.play_door, cls.doors))

    @classmethod
    def doctor_flags(cls, job):
        return 'core' if job.on_core else 'rex' if job.on_rex else 'tui-bot' if job.bot else 'tui'

    @classmethod
    def run_doctor(cls, flags, env):
        """herdr-doctor as each guide runs it: --core on Core, --rex on Rex, --relay for a bot on the TUI. The fake hc
        answers --version; its socket is a scratch path, so no real core is asked; the fake Rex has no real server."""
        argv = {'tui': (), 'tui-bot': ('--relay',), 'core': ('--core',), 'rex': ('--rex',)}[flags]
        core = {'HC': str(FAKE_HC), 'FAKE_HC': str(cls.root / 'doctor-core'), 'HC_SOCKET': str(cls.root / 'none.sock')}
        if flags == 'rex':
            core.update(REX=str(FAKE_REX), FAKE_REX=str(cls.root / 'doctor-rex'))
        result = cls.doctor.doctor(*argv, **core, **env)
        return result.returncode, result.stdout

    @classmethod
    def health_check(cls, job):
        ids = {k: v for k, v in job.client_env().items() if k.startswith(('HERDR_', 'REX_')) and k not in job.base}
        return cls.run_doctor(cls.doctor_flags(job), ids)

    def test_every_declared_pair_played_to_the_end(self):
        declared = sorted((name, backend) for name, row in CLIENTS.items() for backend in row['backends'])
        played = sorted((job.client, job.backend) for job in self.jobs if not job.error and 'finish again' in job.steps)
        self.assertEqual(played, declared)

    # each outcome, for every client and backend
    def outcome(self, oid, check):
        for job in self.jobs:
            with self.subTest(f'{job.client}/{job.backend} {oid}'):
                check(job)

    def step(self, job, name):
        if name not in job.steps:
            self.fail(f'{name} never ran: {job.error or "an earlier step stopped it"}')
        return job.steps[name]

    def ok(self, job, name, *says):
        code, out, err = self.step(job, name)
        self.assertEqual(code, 0, f'{name}: {out}{err}')
        for text in says:
            self.assertIn(text, out, name)
        return out

    def refused(self, job, name, *says):
        code, out, err = self.step(job, name)
        self.assertEqual(code, 2, f'{name}: {out}{err}')
        for text in says:
            self.assertIn(text, out + err, name)

    def events(self, job, state):
        return [q for q in job.queued() if q['payload'].get('state') == state]

    def test_o1_health(self):
        def check(job):
            code, out = self.health[(job.client, job.backend)]
            expected = self.reference[self.doctor_flags(job)]
            server = job.client_env().get('REX_SERVER') if job.on_rex else None
            if server:  # a chat in a Rex pane: its pane's server is the one checked, and named
                expected = (expected[0], expected[1].replace('ok Rex server answers\n', f'ok Rex server answers at {server}\n'
                                                                                         f'ok Rex server at {server} runs on this computer\n'))
            self.assertEqual((code, out), expected, 'the doctor reads the machine, not the client')
            self.assertIn('ok hc 0.1.20' if job.on_core else 'ok backend rex\n' if job.on_rex else 'ok herdr on PATH', out)
            if job.on_rex:  # launchd on macOS, the systemd user service on Linux: named the same for every client
                self.assertIn('Rex watcher', out)
        self.outcome('O1', check)

    def test_o2_start(self):
        def check(job):
            out = self.ok(job, 'new')
            self.assertEqual(out.strip().splitlines()[-1], f'{Job.LEAD} {job.job}')
            if job.backend == 'native':
                self.assertEqual(out.splitlines()[0], f'{ASKED_CORE}, repo {Path(job.repo).resolve()}', '--core names Herdr Core, and the repo')
            self.assertEqual((job.job / 'workdir').read_text().strip(), str(job.repo), 'the job folder is in the jobs root')
            ask = (job.job / 'ask.md').read_text()
            self.assertIn(f'Write hello-{job.client}-{job.backend}.txt with one worker.', ask)
            if job.client == 'codex':
                self.assertIn('00:00.250 screen/frame-01.png', ask)
                self.assertNotIn('CQgH', ask)
                self.assertTrue((job.job / 'screen/frame-01.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
            else:
                self.assertFalse((job.job / 'screen').exists())
            brief = job.lead_brief()
            self.assertFalse((job.job / 'dashboard.toml').exists(), 'neither new nor the JSON reads create a board')
            self.assertNotIn('references/dashboard.md', brief)
            self.assertIn('After an approved deploy, run only a quick smoke check', brief)
            self.assertEqual('--targeted-fix' in brief, job.backend not in ROOM_REFUSED)
            self.assertIn('plan.md', brief)
            self.assertNotIn('poteto-mode', brief, 'no pstack on this machine')
            self.assertEqual(self.step(job, 'new')[2].count('note: pstack is not installed for a Claude lead, so this job runs '
                                                             'without it. To use it for coding jobs: claude plugin marketplace add '), 1)
            self.assertEqual(job.marked, str(job.job), 'the job is marked open until finish')
            owner = job.job / 'owner'
            self.assertEqual(owner.read_text().strip() if owner.is_file() else None, job.bot, 'the job is its starter\'s')
            pointer = f'You are {Job.LEAD}. Read {job.job / "briefs" / (Job.LEAD + ".md")}'
            if job.on_core:
                (lead,) = [r for r in job.calls('run') if job.labels(r).get('stampede.role') == 'lead']
                self.assertTrue(lead[-1].startswith(pointer), 'the brief pointer is the first prompt')
                lead = ' '.join(lead)
            elif job.on_rex:  # the lead is its block's command, in a session of the job's own
                label = f'{Job.NAME}-{job.bot}' if job.bot else Job.NAME
                self.assertEqual(job.rex_label(), label)
                self.assertIn(f'in the Rex session {label} (session:', out)
                lead = job.rex_block(Job.LEAD)
                self.assertEqual((lead['label'], Path(lead['cwd'])), (Job.LEAD, job.repo))
                self.assertTrue(lead['argv'][-1].startswith(pointer), 'the brief pointer is the first prompt')
                cli = [Path(a).name for a in lead['argv']].index('claude')
                self.assertEqual(lead['argv'][0], '/usr/bin/env')
                self.assertIn('STAMPEDE_JOB_KEY=' + job.key, lead['argv'][:cli], 'the push hook knows its agents')
                lead = ' '.join(lead['argv'])
                server = job.rex_server()  # the client's own Rex server, recorded and named on every call of the job's
                self.assertEqual(json.loads((job.job / 'rex.json').read_text())['server'], server)
                named = [row for row in job.rex_argv() if row[:1] != ['whoami']]
                self.assertTrue(all(row[:2] == ['-S', server] for row in named) if server else
                                all(row[:1] != ['-S'] for row in named), named)
            else:
                (lead,) = [c for c in job.herdr_calls() if c.startswith(f'agent start {Job.LEAD} --kind claude')]
                self.assertIn(pointer, job.inbox())
            self.assertIn(f'--model {LEAD_MODEL} --effort low', lead, 'the front door\'s FLEET_LEAD_MODEL and EFFORT')
        self.outcome('O2', check)

    def test_o2_start_each_lead(self):
        """O2 with --lead: claude starts the same lead as no flag; codex starts a hooked Codex lead on its own defaults (the
        front door's FLEET_LEAD_MODEL is a Claude model, so it stays with Claude) and types its brief pointer once it is ready; on
        Herdr Core the Codex lead runs in a Core terminal without its daemon, its brief pointer as its first prompt; a
        backend that does not take a lead refuses it before anything is made."""
        for job in self.leads:
            with self.subTest(f'{job.client}/{job.backend} O2 --lead {job.lead_kind}'):
                if job.lead_kind not in LEADS[job.backend]:
                    self.refused(job, 'new', LEAD_REFUSED[job.backend])
                    self.assertFalse(job.job.exists(), 'nothing is made')
                    continue
                out = self.ok(job, 'new')
                self.assertEqual(out.strip().splitlines()[-1], f'{Job.LEAD} {job.job}')
                pointer = f'You are {Job.LEAD}. Read {job.job / "briefs" / (Job.LEAD + ".md")}'
                brief = job.lead_brief()
                self.assertIn('After an approved deploy, run a smoke check and the full test suite', brief)
                if job.backend != 'native':
                    self.assertIn('follow the fleet skill', brief)
                self.assertIn(f'"dashboard", {json.dumps(str(job.job))}, "--json"]', (job.job / 'dashboard.toml').read_text())
                self.assertIn('references/dashboard.md', brief)
                self.assertNotIn('pstack is not installed', self.step(job, 'new')[2])
                if job.lead_kind == 'hermes' and (job.on_rex or job.on_core):  # any agent whose CLI is on PATH
                    if job.on_rex:
                        self.assertIn(f'{Job.LEAD}\thermes\t', (job.job / 'agents.tsv').read_text())
                        self.assertIn(str(ROOT / 'skills/fleet/SKILL.md'), brief)
                    else:
                        (lead,) = [r for r in job.calls('run') if job.labels(r).get('stampede.role') == 'lead']
                        self.assertEqual(job.labels(lead)['stampede.kind'], 'hermes')
                    self.assertNotIn('poteto-mode', brief, 'pstack is for Claude and Codex')
                    continue
                if job.lead_kind == 'hermes':  # any agent Herdr starts: no flags of stampede's own, typed like a Codex lead
                    (lead,) = [c for c in job.herdr_calls() if c.startswith(f'agent start {Job.LEAD} --kind hermes ')]
                    self.assertTrue(lead.endswith(' --timeout 90000 --'), lead)
                    self.assertTrue(any(c.startswith(f'agent prompt {Job.LEAD} {pointer}') for c in job.herdr_calls()), 'typed once it is ready')
                    self.assertEqual(job.inbox(), '', 'never left in its inbox')
                    self.assertIn('fleet-job types each new line of', brief)
                    self.assertIn(str(ROOT / 'skills/fleet/SKILL.md'), brief)
                    self.assertNotIn('poteto-mode', brief, 'pstack is for Claude and Codex')
                    continue
                command = {'claude': '/pstack:poteto-mode', 'codex': '$pstack:poteto-mode'}[job.lead_kind]  # pstack is there
                self.assertIn(f'If this job is coding work (a feature, a fix, a refactor or a code review), load it first with {command} ', brief)
                if job.lead_kind == 'codex':
                    home = 'CODEX_HOME=' + str(job.codex_home)
                    if job.on_rex:
                        self.assertIn(home, job.rex_block(Job.LEAD)['argv'])
                    elif job.on_core:
                        (run,) = [r for r in job.calls('run') if job.labels(r).get('stampede.role') == 'lead']
                        self.assertIn(home, run)
                    else:
                        shell = job.lead_env()
                        self.assertEqual(shell.get('CODEX_HOME'), str(job.codex_home))
                        self.assertEqual(shell.get('HERDR_EVENTS_DIR'), str(job.events))
                if job.on_rex and job.lead_kind == 'claude':
                    self.assertIn(f'--model {LEAD_MODEL} --effort low', ' '.join(job.rex_block(Job.LEAD)['argv']))
                    continue
                if job.on_rex:  # a Codex lead: its block's command, pointer last; its inbox is typed into its pane
                    argv = job.rex_block(Job.LEAD)['argv']
                    self.assertTrue(argv[-1].startswith(pointer), 'the brief pointer is the first prompt')
                    lead = ' '.join(argv)
                    self.assertIn('-m gpt-6.3-astra -c model_reasoning_effort="xhigh"', lead, 'a Claude FLEET_LEAD_MODEL stays with Claude')
                    self.assertIn('-c sandbox_workspace_write.network_access=true', lead)
                    self.assertIn('codex-notify', lead)
                    self.assertIn('fleet-job types each new line of', brief)
                    self.assertNotIn('typed in your pane', brief)
                    continue
                if job.lead_kind == 'claude' and job.on_core:
                    (lead,) = [r for r in job.calls('run') if job.labels(r).get('stampede.role') == 'lead']
                    self.assertFalse(any(arg.startswith('XDG_CONFIG_HOME=') for arg in lead))
                    self.assertIn(f'--model {LEAD_MODEL} --effort low', ' '.join(lead))
                    continue
                if job.on_core:  # a Codex lead in a Core terminal
                    (lead,) = [r for r in job.calls('run') if job.labels(r).get('stampede.role') == 'lead']
                    self.assertIn(f'XDG_CONFIG_HOME={job.root / "custom config"}', lead)
                    self.assertTrue(lead[-1].startswith(pointer), 'the brief pointer is the first prompt')
                    lead = ' '.join(lead)
                    self.assertIn('/codex ', lead)
                    self.assertIn('-m gpt-6.3-astra -c model_reasoning_effort="xhigh" --no-daemon', lead)
                    self.assertIn('FLEET_LEAD_ALLOW=test-lead-model,gpt-6.3-astra', lead)
                    self.assertIn('-c sandbox_workspace_write.network_access=true', lead)
                    self.assertNotIn('--session-id', lead, 'Codex names its own session')
                    self.assertIn('prints APPROVED', brief)
                    self.assertNotIn('typed in your pane', brief)
                    if job.backend == 'native':  # no hooks and no inbox: Core types the news into its terminal
                        self.assertNotIn('codex-notify', lead)
                        self.assertIn('Core types the news into this terminal', brief)
                        continue
                    self.assertIn('codex-notify', lead)
                    self.assertIn('fleet-job types each new line of', brief)
                    self.assertIn('into this terminal', brief)
                    continue
                (lead,) = [c for c in job.herdr_calls() if c.startswith(f'agent start {Job.LEAD} --kind {job.lead_kind} ')]
                if job.lead_kind == 'claude':
                    self.assertIn(f'--model {LEAD_MODEL} --effort low', lead)
                    self.assertIn(pointer, job.inbox())
                    continue
                self.assertIn('-m gpt-6.3-astra -c model_reasoning_effort="xhigh"', lead, 'a Claude FLEET_LEAD_MODEL stays with Claude')
                self.assertIn('-c sandbox_workspace_write.network_access=true', lead)
                self.assertIn('codex-notify', lead)
                self.assertTrue(any(c.startswith(f'agent prompt {Job.LEAD} {pointer}') for c in job.herdr_calls()), 'typed once it is ready')
                self.assertEqual(job.inbox(), '', 'never left in its inbox')
                self.assertIn('fleet-job types each new line of', brief)

    def test_o3_workers(self):
        def check(job):
            runs = {job.labels(r).get('stampede.agent'): r for r in job.calls('run')}
            if job.backend == 'native':
                return self.native_helpers(job, runs)
            for kind in KINDS:
                agent = 'build-' + kind
                if kind not in WORKERS[job.backend]:
                    self.refused(job, 'start ' + kind, REFUSED[job.backend][kind])
                    self.assertNotIn(agent, runs)
                    self.assertFalse(any(c.startswith(f'agent start {agent} ') for c in job.herdr_calls()))
                    if job.on_rex:
                        self.assertNotIn(agent, json.loads((job.job / 'rex.json').read_text())['agents'], 'no pane opened')
                elif job.backend == 'core' and kind in HANDED:
                    self.refused(job, 'start ' + kind + ' on core', UNHANDED)
                    self.ok(job, 'start ' + kind, f'STARTED {agent} (pane {job.WS}:p')
                    self.assertNotIn(agent, runs, 'a handed kind never runs in a Core terminal')
                    self.assertTrue(any(c.startswith(f'agent start {agent} --kind {kind}') for c in job.herdr_calls()))
                elif job.backend == 'core':
                    self.ok(job, 'start ' + kind, f'STARTED {agent} (t')
                    self.assertEqual(Path(job.program(runs[agent])[0]).name, kind)
                elif job.on_rex:
                    self.ok(job, 'start ' + kind, f'STARTED {agent} (Rex pane block:', ', tab lead)')
                    self.assertIn(kind, [Path(a).name for a in job.rex_block(agent)['argv']])
                    self.assertEqual(job.rex_block(agent)['argv'][-1], job.worker_pointer(agent))
                else:
                    self.ok(job, 'start ' + kind, 'DELIVERED' if kind == 'claude' else 'SUBMITTED ' + agent)
                    self.assertTrue(any(c.startswith(f'agent start {agent} --kind {kind}') for c in job.herdr_calls()))
            if job.backend == 'tui':
                splits = [c for c in job.herdr_calls() if c.startswith('pane split ')]
                self.assertEqual(splits, [f'pane split --pane {job.WS}:p{n} --direction {way} --cwd {job.repo} --no-focus'
                                          for n, way in [(1, 'right'), (2, 'down'), (1, 'down')]])
                self.assertIn('Do not split first', job.lead_brief())
            if job.on_rex:  # both workers and both rooms split in the lead tab
                self.assertEqual([c[0] for c in job.rex_calls() if c[0] in ('new', 'run', 'split')], ['new', 'split', 'split', 'split', 'split'])
            self.no_key(job)
        self.outcome('O3', check)

    def test_o3_a_clean_room(self):
        """start --clean-room: the room's worker gets its copy of the brief and never the job folder; a relay job refuses it."""
        def check(job):
            if job.backend in ROOM_REFUSED:
                self.refused(job, 'start room', ROOM_REFUSED[job.backend])
                self.assertFalse(job.room.exists(), 'a refused room is never made')
                return
            pointer = f'Read {job.room / "BRIEF.md"} and do everything it says.'
            if job.backend == 'native':
                self.ok(job, 'start room', f'STARTED {job.ROOM} (t', f') under {Job.LEAD}')
                run = next(r for r in job.calls('run') if job.labels(r).get('stampede.agent') == job.ROOM)
                argv, cwd = job.program(run), job.option(run, '--cwd')
            elif job.on_rex:
                self.ok(job, 'start room', f'STARTED {job.ROOM} (Rex pane block:')
                argv, cwd = job.rex_block(job.ROOM)['argv'], job.rex_block(job.ROOM)['cwd']
            else:
                self.ok(job, 'start room', 'DELIVERED')
                argv = next(c for c in job.herdr_calls() if c.startswith(f'agent start {job.ROOM} ')).split()
                cwd = str(job.room)
                self.assertIn(pointer, job.inbox(job.ROOM))
            self.assertEqual(cwd, str(job.room))
            self.assertNotIn('--add-dir', argv)
            self.assertTrue(job.backend == 'tui' or pointer in argv[-1], argv[-1])
            self.assertEqual(json.loads((job.job / 'rooms.json').read_text()), {job.ROOM: str(job.room), job.FIX: str(job.fix)})
        self.outcome('O3', check)

    def test_o3_targeted_fix(self):
        def check(job):
            if job.backend in ROOM_REFUSED:
                self.refused(job, 'start fix', ROOM_REFUSED[job.backend])
                self.assertFalse(job.fix.exists())
                return
            self.ok(job, 'start fix', 'DELIVERED' if job.backend == 'tui' else f'STARTED {job.FIX}')
            if job.backend == 'native':
                run = next(r for r in job.calls('run') if job.labels(r).get('stampede.agent') == job.FIX)
                argv = job.program(run)
                self.assertEqual(job.option(run, '--cwd'), str(job.fix))
            elif job.on_rex:
                argv = job.rex_block(job.FIX)['argv']
                self.assertEqual(job.rex_block(job.FIX)['cwd'], str(job.fix))
            else:
                argv = next(c for c in job.herdr_calls() if c.startswith(f'agent start {job.FIX} ')).split()
            self.assertEqual(argv[argv.index('--effort') + 1], 'low')
            self.assertNotIn('--add-dir', argv)
            self.assertNotIn('--resume', argv)
            self.assertIn(str(job.fix / 'BRIEF.md'), job.inbox(job.FIX) if job.backend == 'tui' else argv[-1])
            self.assertEqual((job.fix / 'files/label.txt').read_text(), 'Order')
            self.assertIn('one quick smoke check', (job.fix / 'BRIEF.md').read_text())
        self.outcome('O3', check)

    def no_key(self, job):
        """No start presses a key: the fakes show no Claude MCP prompt, the one screen a start answers (tests/test_mcp_prompt.py)."""
        self.assertEqual(job.pressed, [], 'a start pressed a key with no MCP prompt on the screen')

    def native_helpers(self, job, runs):
        """O3 on a native job: claude and codex helpers as Core children of the lead, a program helper the same way, and
        every other kind refused with or without --pane, nothing started."""
        lead = job.address(Job.LEAD)
        for kind in KINDS:
            agent = 'build-' + kind
            if kind in WORKERS['native']:
                self.ok(job, 'start ' + kind, f'STARTED {agent} (t', f') under {Job.LEAD}')
                self.assertEqual(Path(job.program(runs[agent])[0]).name, kind)
                self.assertEqual(job.option(runs[agent], '--parent'), lead, 'a helper is a Core child of its starter')
                self.assertEqual(job.labels(runs[agent])['stampede.kind'], kind)
            else:
                self.refused(job, 'start ' + kind, REFUSED['native'][kind])
                self.refused(job, 'start ' + kind + ' --pane', NATIVE_PANE)
                self.assertNotIn(agent, runs)
                self.assertFalse(any(c.startswith(f'agent start {agent} ') for c in job.herdr_calls()), 'nothing goes to Herdr')
        self.ok(job, 'start program', f'STARTED watch-ci (t', f') under {Job.LEAD}')
        self.assertEqual(job.program(runs['watch-ci']), ['sleep', '60'])
        self.assertEqual((job.labels(runs['watch-ci'])['stampede.kind'], job.option(runs['watch-ci'], '--parent')), ('program', lead))
        place = lambda name: tuple(job.labels(runs[name]).get(k) for k in ('herdr.tab', 'stampede.pane', 'stampede.split', 'stampede.beside'))
        self.assertEqual([place(n) for n in (Job.LEAD, 'build-claude', 'build-codex', 'watch-ci')],  # the owner's 2x2 on main
                         [('main', '1', None, None), ('main', '2', 'right', Job.LEAD), ('main', '3', 'down', 'build-claude'),
                          ('main', '4', 'down', Job.LEAD)])
        self.no_key(job)

    def heard(self, job):
        """What reached the lead: its inbox file, or on a native job what Core typed into its terminal."""
        return '\n'.join(job.sent(Job.LEAD)) if job.backend == 'native' else job.inbox()

    def test_o4_question(self):
        def check(job):
            if job.on_rex and not job.bot:  # finding F19: a local Rex job has no phone, so the lead asks in its own pane
                self.refused(job, 'ask', NO_PHONE, 'ask the owner with your own question card, or start the job with --front-door')
                self.assertEqual((job.asked(), job.moshi()), ('', ''), 'no card went anywhere')
                self.ok(job, 'post', 'POSTED 001 to the outbox only')
                return
            out = self.ok(job, 'ask', 'ASKED ')
            if job.bot:
                self.assertIn('sent to ' + job.bot, out)
                (event,) = self.events(job, 'question')
                self.assertEqual((event['route'], event['payload']['owner']), (job.bot, job.bot))
                self.assertEqual((event['payload']['question'], event['payload']['options']), (QUESTION, [ANSWER, 'no']))
                self.ok(job, 'answer', 'SUBMITTED' if job.backend == 'native' else 'DELIVERED')
                self.assertIn(f'ANSWER {event["payload"]["ask"]} {QUESTION}: {ANSWER}', self.heard(job))
                self.assertEqual(job.asked(), '', 'no phone card in a bot\'s job')
            else:
                self.assertIn(f'--option {ANSWER} --option no -- {QUESTION}', job.asked())
                self.assertIn(f'ANSWER {QUESTION}: {ANSWER}', self.heard(job))
                self.assertEqual(self.events(job, 'question'), [])
            item = job.job.absolute() / 'outbox/001.md'
            self.assertIn(POST, item.read_text(), 'the outbox stays the record')
            if job.bot:
                self.ok(job, 'post', f'POSTED 001 to {job.bot} (and {item})')
                (event,) = self.events(job, 'post')
                self.assertEqual((event['route'], event['payload']['owner'], event['payload']['text'], event['payload']['outbox']),
                                 (job.bot, job.bot, POST, '001'))
                self.assertNotIn('pane', event['payload'])
                self.assertEqual([Path(f).name for f in event['payload']['files']], ['plan.md'])
                self.assertFalse(Path(event['payload']['files'][0]).stat().st_mode & 0o222, 'the copy the bot shows is read-only')
                self.refused(job, 'approve plan inside', f'in a job the bot {job.bot} relays, approve runs only from the bot', SAY_SO)
                self.ok(job, 'approve plan')
                self.assertIn('plan ', (job.job / 'approved').read_text(), 'the bot recorded the yes to the plan it was sent')
                self.assertIn('Start the helpers the plan names' if job.backend == 'native' else 'Start the panes the plan names',
                              self.heard(job))
            else:
                self.ok(job, 'post', 'POSTED 001 to the outbox only')
                self.assertEqual(self.events(job, 'post'), [])
            self.assertEqual(job.moshi(), '', 'no card went to the real phone command')
        self.outcome('O4', check)

    def test_o5_gate(self):
        def check(job):
            if job.on_rex and not job.bot:  # finding F19: no phone, so a merge gate is refused before it is made, and stays the owner's
                self.refused(job, 'gate', NO_PHONE, 'a merge or a push to the default branch takes a recorded yes')
                self.assertEqual(list((job.job / 'gates').glob('*.json')), [], 'no gate made')
                brief = job.lead_brief()
                self.assertIn('a merge or a push to the default branch takes only a recorded yes', brief)
                return
            said = self.ok(job, 'gate', 'GATE ' + job.ident)
            self.assertNotIn('typed in your pane', said, 'a merge gate opens only on the recorded yes, for every client')
            self.assertEqual(json.loads((job.job / 'gates' / (job.ident + '.json')).read_text())['kind'], 'merge')
            notice = 'A typed yes does not count on Core; answer in the chat or on the phone that started this job.'
            brief = job.lead_brief()
            self.assertIn('A merge and a push to the default branch open only with a gate asked with --kind merge', brief)
            typed = ['typed ' + text for text in ('yes', 'approve', 'go ahead')] if job.on_core else []
            if job.on_core:
                self.assertIn(f'reply with one short line: "{notice}"', brief)
                for step in typed:
                    self.ok(job, step, 'SUBMITTED' if job.backend == 'native' else 'DELIVERED')
            else:
                self.assertNotIn(notice, brief)
            refused = ['approve other commit', 'approve inside Herdr', 'approve in a Core terminal'] \
                + (['approve inside Rex'] if job.on_rex else []) + ([] if job.bot else ['approve'])
            self.assertEqual(list(job.closed), ['the ask'] + typed + refused)
            for after, (code, recorded) in job.closed.items():  # no yes yet: the gate stays shut
                self.assertEqual((code, recorded), (2, False), f'the gate opened after {after}')
                self.refused(job, 'gate-ok after ' + after, 'has no recorded yes')
            local = 'belongs to a job started locally'  # what is wrong with the gate is said first
            self.refused(job, 'approve inside Herdr', SAY_SO if job.bot else local)
            self.refused(job, 'approve in a Core terminal', SAY_SO if job.bot else local)
            if job.on_rex:
                self.refused(job, 'approve inside Rex', 'approve-gate runs only outside Rex and Herdr', SAY_SO)
            self.refused(job, 'approve other commit')
            self.refused(job, 'gate-ok other commit', 'a push after the yes withdraws it')
            question = f'Gate {job.ident} (merge) (PR #3) at {SHA[:12]}\nTargeted tests passed. Review status unknown.\n{GATE}?'
            self.assertIn('Could this change break anything outside the files I touched?', brief)
            self.assertIn('If yes, run the full suite. If no, test only the changed part.', brief)
            if job.bot:
                (event,) = self.events(job, 'gate')
                self.assertEqual((event['payload']['question'], event['payload']['options']), (question, ['yes', 'no']))
                self.assertEqual((event['route'], event['payload']['sha'], event['payload']['action']), (job.bot, SHA, GATE))
                self.assertIn(f'approve-gate {job.job} {job.ident} --sha {SHA}', event['payload']['approve'])
                self.refused(job, 'approve other commit', 'a stale yes')
                self.ok(job, 'approve', f'APPROVED {job.ident} at {SHA}')
                self.ok(job, 'gate-ok', f'APPROVED {job.ident} by owner in {job.bot} chat')
            else:
                self.assertIn('--option yes --option no -- ' + question, job.asked())
                self.refused(job, 'approve', 'belongs to a job started locally')  # what is wrong with the gate first, then where it runs
                self.ok(job, 'gate-ok', f'APPROVED {job.ident} by owner, through ask')
                self.assertEqual(self.events(job, 'gate'), [])
        self.outcome('O5', check)

    def test_o6_tell(self):
        def check(job):
            if job.backend == 'native':  # every tell is one hc send, working or not; Core holds it for a person's draft
                self.ok(job, 'tell lead', f'SUBMITTED {Job.LEAD} ({job.address(Job.LEAD)})')
                self.assertIn('Use the repo root', job.sent(Job.LEAD))
                address = job.address(job.worker)
                for step in ('tell worker', 'tell working worker', 'tell done worker'):
                    self.ok(job, step, f'SUBMITTED {job.worker} ({address})')
                self.assertEqual(job.sent(job.worker), ['Check the path', 'And the error path', 'And the docs'])
                self.assertFalse(any('--if' in c or '--force' in c for c in job.calls('send')), 'never guarded, never forced')
                return
            self.ok(job, 'tell lead', f'DELIVERED {Job.LEAD} (inbox file)')
            self.assertIn('Use the repo root', job.inbox())
            if job.on_rex:  # herdr-send's rules: never into a working agent or the owner's focus; done when the status moves
                self.ok(job, 'tell worker', 'SUBMITTED ' + job.worker)
                self.refused(job, 'tell working worker', f'FAILED {job.worker} (working: tell it after its turn)')
                self.refused(job, 'tell focused worker', f'FAILED {job.worker} (the owner is focused on its pane)')
                self.ok(job, 'tell done worker', 'SUBMITTED ' + job.worker)
                self.assertEqual(job.rex_block(job.worker)['sent'], ['Check the path', 'And the docs'])
                self.assertEqual(job.rex_block(Job.LEAD)['sent'], [], 'nothing is typed into the lead')
            elif job.backend == 'core':
                address = job.address(job.worker)
                self.ok(job, 'tell worker', f'SUBMITTED {job.worker} ({address})')
                self.refused(job, 'tell working worker', f'FAILED {job.worker} (working: tell it after its turn)')
                self.ok(job, 'tell done worker', f'SUBMITTED {job.worker} ({address})')
                self.assertEqual(job.state()['terminals'][address]['sent'], ['Check the path', 'And the docs'])
                idle, done = job.calls('send')  # the idle send is guarded; a done worker takes it at once
                self.assertEqual((idle[-5:-2], '--if' in done), (['--if', 'idle', '--'], False))
            else:
                self.ok(job, 'tell worker', 'SUBMITTED ' + job.worker)
                self.assertTrue(any(c.startswith(f'agent prompt {job.worker} Check the path') for c in job.herdr_calls()))
                code, out, err = self.step(job, 'focused inbox')
                self.assertEqual(code, 1, out + err)
                self.assertIn('cannot read the focused prompt', out)
                self.assertIn('agent read', job.focused_calls)
                self.assertNotIn('agent prompt', job.focused_calls)
                self.assertNotIn('send-keys', job.focused_calls)
        self.outcome('O6', check)

    def test_o7_finish(self):
        def check(job):
            self.ok(job, 'finish', f'FINISHED {job.job}')
            self.ok(job, 'finish again', f'FINISHED {job.job}')
            self.assertFalse(job.marker.exists(), 'finish cleared the marker')
            self.assertEqual((job.job / 'finished').read_text().strip(), SUMMARY)
            code, out, _ = self.step(job, 'dashboard')
            row = next(r for r in json.loads(out)['jobs'] if r['folder'] == str(job.job)) if code == 0 else None
            self.assertEqual(row and (row['state'], row['summary'], row['backend'], row['owner']),
                             ('done', SUMMARY, job.backend, job.bot or 'local'), 'stampede dashboard reads the finished job')
            code, out, _ = self.step(job, 'dashboard job')
            doc = json.loads(out) if code == 0 else {}
            self.assertEqual((doc.get('state'), doc.get('needs'), {a['state'] for a in doc.get('agents', [])}),
                             ('done', [], {'done'}), 'the job\'s own board reads it done: every agent, and nothing waits')
            done = self.events(job, 'done')
            if job.bot:
                self.assertEqual(len(done), 1, 'one done event')
                self.assertEqual((done[0]['route'], done[0]['payload']['summary']), (job.bot, SUMMARY))
            else:  # the ordinary relay: no route of the client's own, so the event is logged once; a local Rex job's end
                self.assertEqual(done, [])  # stays on the machine, as every Rex event of a job no bot started
                self.assertEqual(job.relay_log().count('stampede pane=- state=done'), 0 if job.on_rex else 1)
            if job.on_rex:  # finish closes nothing: it says how to close the session
                close = f'rex -S {job.rex_server()} kill session:' if job.rex_server() else 'env -u REX_SERVER rex kill session:'
                self.assertIn(f'the Rex session {job.rex_label()} stays open for reading: {close}', self.step(job, 'finish')[1])
        self.outcome('O7', check)

    def test_o8_reopen_safe(self):
        def check(job):
            runs, herdr = job.before_reopen
            if job.on_rex:
                self.refused(job, 'reopen', 'reopen is for a native job (new --core)', 'is a rex job')
                self.assertFalse([c for c in job.rex_calls()[runs:] if c[0] in ('new', 'run', 'split', 'send')], 'nothing opened')
            elif job.backend == 'native':  # one LIVE line per node of the record, nothing started
                out = self.ok(job, 'reopen')
                self.assertEqual(sorted(out.split()[1] for out in out.strip().splitlines()),
                                 sorted([Job.LEAD, 'build-claude', 'build-codex', 'watch-ci', Job.ROOM, Job.FIX]))
                self.assertTrue(all(row.startswith('LIVE ') for row in out.strip().splitlines()), out)
                self.assertEqual(job.after_end, runs, 'nothing started')
                self.refused(job, 'reopen refused', 'REFUSED build-claude:', 'workers.forbid',
                             'nothing started. Run stampede config show, change the rule at the source it reports')
                self.assertEqual(job.after_refusal, job.after_end, 'policy refusal started nothing')
                out = self.ok(job, 'reopen ended')  # the helpers ended: no work handed out by the reopen itself
                self.assertIn(f'LIVE {Job.LEAD} (', out)
                self.assertRegex(out, r'(?m)^STARTED build-claude \(t\d+\) under ' + re.escape(Job.LEAD) + '$')
                self.assertIn('SKIPPED build-codex (codex keeps no session to resume: --fresh starts it again with its brief)', out)
                self.assertIn('SKIPPED watch-ci (a program: --rerun-programs runs it again)', out)
                self.assertEqual([job.labels(r)['stampede.agent'] for r in job.calls('run')[job.after_end:]], ['build-claude'])
                self.assertEqual(job.labels(job.calls('run')[-1]).get('stampede.pane'), '2', 'the place it had')
            elif job.backend == 'core':
                out = self.ok(job, 'reopen', f'LIVE {job.key}: no agent to restart')
                self.assertEqual(len(job.calls('run')), runs, 'nothing started')
                for kind in HANDED:
                    self.assertIn(f'LIVE build-{kind} (pane {job.WS}:p', out)
                started = [c for c in job.herdr_calls()[herdr:] if c.startswith(('agent start', 'agent prompt', 'agent send-keys'))]
                self.assertEqual(started, [], 'reopen never starts or types into a handed agent')
            else:
                self.ok(job, 'snapshot')
                self.refused(job, 'reopen', 'a workspace labelled xc is already open')
                started = [c for c in job.herdr_calls()[herdr:] if c.startswith(('workspace create', 'agent start', 'tab create'))]
                self.assertEqual(started, [], 'nothing started')
        self.outcome('O8', check)

    def test_o9_no_poll(self):
        def check(job):
            if not job.bot:
                self.skipTest('a local client is woken by its own pane or card; O9 is for a bot')
            self.ok(job, 'turn end')
            if job.on_rex:  # the Rex watcher's done and its notice, and the owner's Claude hook in the lead's pane
                self.ok(job, 'turn end notice')
                self.ok(job, 'hook turn end')
                self.ok(job, 'blocked notice')
            self.assertEqual(job.queue_after_turn_end, job.queue_before, 'a plain turn end of an open job never wakes the bot')
            self.assertIn('job-skip', job.relay_log())
            asked = [q['payload'] for q in job.queued() if q['payload'].get('source') == 'stampede']
            self.assertEqual(sorted(e['state'] for e in asked), ['done', 'gate', 'post', 'question'])
            for event in asked:  # each carries what the bot does next, so it never reads the job to find out
                self.assertTrue(event.get('answer') or event.get('approve') or event.get('summary') or event.get('text'), event)
            if job.backend == 'tui' and job.row['owner_from'] == 'env':
                return  # finding F2: the lead's block never reaches this bot (test_f2_an_owner_set_by_env_hears_its_panes)
            self.assertEqual([(q['route'], q['payload']['state']) for q in job.queued() if q['payload'].get('source') != 'stampede'],
                             [(job.bot, 'blocked')], 'the lead\'s block wakes the bot')
        self.outcome('O9', check)

    def test_o10_front_door(self):
        """O10: every client outside Herdr runs a --front-door job by its outbox alone, the same loop on the TUI and on a
        native job: wait hands it each item, the item's own lines answer a question and record a gate's yes, approve takes
        only the plan it was handed, and wait names a blocked lead, the done item and a lead that is gone."""
        for job in self.doors:
            with self.subTest(f'{job.client}/{job.backend} O10'):
                self.assertEqual(job.error, '')
                if job.backend == 'core':
                    self.refused(job, 'new', FRONT_DOOR_REFUSED)
                    self.assertFalse(job.job.exists(), 'nothing is made')
                    continue
                self.ok(job, 'new')
                self.assertTrue((job.job / 'front-door').is_file())
                native = job.backend == 'native'
                self.assertIn('Core types the answer into your terminal' if native else 'it comes to your inbox', self.ok(job, 'ask'))
                self.ok(job, 'wait question', '# 001 question', QUESTION, 'Answer with: fleet-job tell')
                self.ok(job, 'answer', 'SUBMITTED' if native else 'DELIVERED')
                self.assertRegex(job.heard(), rf'ANSWER [0-9a-f]{{12}} {re.escape(QUESTION)}: {re.escape(ANSWER)}')
                self.ok(job, 'post', 'POSTED 002 for the front door to relay')
                self.ok(job, 'wait plan', '# 002 post', 'plan.md')
                self.refused(job, 'approve inside', SAY_SO)
                self.ok(job, 'approve')
                self.assertIn('Start the helpers the plan names' if native else 'Start the panes the plan names', job.heard())
                self.ok(job, 'gate', f'GATE {job.ident} posted to the front door as outbox 003')
                self.ok(job, 'wait gate', '# 003 gate', f'Test results unknown. Review status unknown.\n{GATE}?\n- Yes\n- No',
                        '--feedback', '--after-checks', f'approve-gate {job.job} {job.ident} --sha {SHA}')
                self.refused(job, 'gate-ok before', 'has no recorded yes')
                self.refused(job, 'approve-gate inside', SAY_SO)
                self.ok(job, 'approve-gate', f'APPROVED {job.ident} at {SHA}')
                self.assertIn(f'GATE {job.ident} APPROVED by owner in {job.client} chat', job.heard())
                self.ok(job, 'gate-ok', f'APPROVED {job.ident} by owner in {job.client} chat')
                self.ok(job, 'wait blocked', f'BLOCKED {Job.LEAD}: permission' if native else f'BLOCKED_ON_CARD {Job.LEAD}')
                self.ok(job, 'finish', f'FINISHED {job.job}')
                self.ok(job, 'wait done', '# 004 done', SUMMARY)
                self.ok(job, 'wait gone', f'LEAD_GONE {Job.LEAD}')
                self.assertEqual(job.queued(), [], 'no bot hears a front-door job')
                self.assertEqual((job.asked(), job.moshi()), ('', ''), 'no phone card')

    # findings: where a client does worse than another, each with its proof; a fix makes its test an unexpected success

    def test_f1_a_bots_core_start_names_its_owner(self):  # fixed: the bot guides' Core start sets HERDR_EVENTS_OWNER
        """F1: over ssh a bot has no workspace on Core, so only HERDR_EVENTS_OWNER makes the job its own. Run without it,
        the job is local: its questions and gates go to the phone and its finish to the default route, and the bot never
        hears them. The bot guides' Core start names it."""
        bot = next(name for name, row in CLIENTS.items() if row.get('bot'))
        job = Job(bot, CLIENTS[bot], 'core', self.root / 'f1', WORKERS, HANDED)
        (job.root / 'ask.md').write_text('Write hello.txt\n')
        env = {k: v for k, v in job.client_env().items() if k != 'HERDR_EVENTS_OWNER'}  # the guide's command as written
        code, out, err = job.run('new', (ROOT / 'scripts/stampede', 'new', '--core', '--relay', '--file', job.root / 'ask.md', '--cwd',
                                         job.repo, '--name', Job.NAME), env, 'sshd')
        self.assertEqual(code, 0, out + err)
        self.assertFalse((job.job / 'owner').is_file(), 'proof: run as written, the job is local')
        for doc in ('remote/grokbot/herdr.md', 'remote/other.md'):
            for line in (ROOT / doc).read_text().splitlines():
                if 'stampede new --core' in line:
                    self.assertIn('HERDR_EVENTS_OWNER', line, doc)

    @unittest.expectedFailure
    def test_f2_an_owner_set_by_env_hears_its_panes(self):
        """F2: on the TUI, a bot that names itself with HERDR_EVENTS_OWNER at new (docs/SAFETY.md) owns the job's
        questions, gates and finish, but new does not tag the workspace, so the panes' own blocked, permission, stale and
        dead events go to the default route. On Core, new tags the job's key, so the follower's do reach it."""
        for job in self.jobs:
            if job.bot and job.backend == 'tui' and job.row['owner_from'] == 'env':
                self.assertEqual((job.events / 'owners' / job.WS).read_text().strip() if (job.events / 'owners' / job.WS).is_file()
                                 else '', 'owner=' + job.bot, 'new tags the workspace with the job\'s bot')
                blocked = [q for q in job.queued() if q['payload'].get('state') == 'blocked']
                self.assertEqual([q['route'] for q in blocked], [job.bot])


    @unittest.expectedFailure
    def test_f19_a_local_rex_job_asks_the_owner(self):
        """F19: a Rex job started locally has no phone yet (docs/REX.md), so its lead's ask and ask --gate are refused: it
        asks in its own pane, and a merge or a push to the default branch, which take only a recorded yes, never open. On
        the Herdr TUI the same job's questions and gates reach the phone. Fixed when a local Rex job's do."""
        for job in self.jobs:
            if job.on_rex and not job.bot:
                self.assertEqual((self.step(job, 'ask')[0], self.step(job, 'gate')[0]), (0, 0), f'{job.client}/rex')

    @unittest.expectedFailure
    def test_f20_a_chat_in_rex_records_a_gates_yes(self):
        """F20: a chat in a Rex pane is inside Rex, where approve and approve-gate refuse (an agent's own say-so never
        counts), and a local Rex job has no phone (F19). So a gate of a job it starts opens only when the owner runs the
        front door's approve-gate line in a plain terminal outside Rex. A chat in Herdr has the phone."""
        job = Job('rex-chat', CLIENTS['rex-chat'], 'rex', self.root / 'f20', WORKERS, HANDED, door=True)
        job.start()
        self.assertEqual(job.steps['new'][0], 0, job.steps['new'])
        job.lead('gate', 'ask', job.job, '--gate', '--sha', SHA, '--pr', '3', GATE)
        argv = job.answer_line(1)
        code, out, err = job.front('approve-gate', *argv[1:-1], argv[-1].replace('<chat>: <their exact words>', "rex-chat: 'yes'"))
        self.assertIn(SAY_SO, err, 'proof: refused inside Rex')
        self.assertEqual(code, 0, 'the chat in Rex records the owner\'s yes')

    def test_f17_a_native_ask_says_where_the_answer_goes(self):  # fixed: ask names the lead's terminal on a native job
        """F17: on a native job the answer is typed into the lead's terminal (there is no inbox), and ask told the lead the
        answer goes to, or comes to, its inbox, for a bot and for the phone alike."""
        for job in self.jobs:
            if job.backend == 'native':
                self.assertNotIn('inbox', self.step(job, 'ask')[1], f'{job.client}/native')

    # findings of the live runs (docs/CLIENTS.md, "Found by the live runs") that the fakes can show
    def fresh(self, name, backend, where='outside'):
        """A new job of its own for a finding, started by the first client that runs where it says."""
        client = next(c for c, row in CLIENTS.items() if row['where'] == where)
        job = Job(client, CLIENTS[client], backend, self.root / name, WORKERS, HANDED)
        job.start()
        self.assertEqual(job.steps['new'][0], 0, job.steps['new'])
        return job

    def card_from_a_tui_pane(self):
        """A local TUI job's lead asks with its pane's environment, which holds no FLEET_ASK_CMD of the front door's.
        One job, for F5 and F6."""
        if getattr(type(self), 'card_job', None):
            return type(self).card_job
        type(self).card_job = job = self.fresh('card', 'tui')
        pane = {k: v for k, v in job.lead_env().items() if k != 'FLEET_ASK_CMD'}
        code, out, err = job.run('ask from the pane', (STAMPEDE, 'ask', job.job, QUESTION, '--option', ANSWER), pane)
        self.assertEqual(code, 0, out + err)
        self.assertTrue(job.until(lambda: job.asked() or job.moshi()), 'no card at all')
        return job

    def test_f4_a_herdr_refusal_at_start_is_one_line(self):  # fixed after 0.1.8: main() catches Herdr's error too
        """F4: on the TUI, a Herdr refusal at start, such as a worker name a pane of another job already holds (Herdr's
        agent names are global), ends in a Python traceback: main() catches HcError, not HerdrError. On Core, one line."""
        job = self.fresh('f4', 'tui')
        herdr, _ = fake_herdr(job.repo, start_error='agent_name_taken')
        self.addCleanup(shutil.rmtree, Path(herdr).parent, True)
        argv = (STAMPEDE, 'start', job.job, 'build-taken', '--kind', 'codex', '--pane', 'w9:p9', '--brief', valid_brief(job.job, 'build-taken'))
        code, out, err = job.run('start a taken name', argv, {**job.lead_env(), 'HERDR': herdr})
        self.assertNotEqual(code, 0)
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertTrue(err.startswith('stampede start: herdr agent start'), err)

    @unittest.expectedFailure
    def test_f5_a_tui_lead_asks_through_the_front_doors_command(self):
        """F5: a TUI lead runs with its pane's environment, so of the front door's settings only FLEET_LEAD_MODEL and
        FLEET_LEAD_EFFORT (which new reads itself) reach it: its cards go to Moshi, not to the front door's
        FLEET_ASK_CMD. On Core, launch_env carries every setting. Fixed when a lead with its pane's environment asks
        through the front door's FLEET_ASK_CMD, and nothing reaches Moshi."""
        job = self.card_from_a_tui_pane()
        self.assertEqual(job.moshi(), '', 'the card went to Moshi')
        self.assertIn(QUESTION, job.asked(), 'the front door\'s FLEET_ASK_CMD asked it')

    @unittest.expectedFailure
    def test_f6_a_phone_card_names_its_job(self):
        """F6: a card on the phone carries the question and --source fleet, but no job, so with several jobs open
        the owner tells their cards apart by the question alone."""
        job = self.card_from_a_tui_pane()
        self.assertRegex(job.asked() or job.moshi(), rf'\b{Job.NAME}\b', 'the card names its job')

    @unittest.expectedFailure
    def test_f7_a_kind_a_backend_does_not_take_is_refused_before_its_brief(self):
        """F7: start checks the brief before the kind, so with an incomplete brief a hermes or kimi start on the TUI, or a
        cursor start on Core without --pane, names the missing sections, not why that backend takes no such start. Either
        way nothing starts."""
        for backend in ('tui', 'core'):
            job = self.fresh('f7-' + backend, backend)
            brief = job.job / 'briefs/probe.md'
            brief.write_text('## Goal\nProbe.\n')
            for kind in sorted(set(KINDS) - set(WORKERS[backend]) if backend == 'tui' else HANDED):
                where = ('--pane', f'{job.WS}:p9') if backend == 'tui' else ()
                code, out, err = job.run('start ' + kind, (STAMPEDE, 'start', job.job, 'probe-' + kind, '--kind', kind,
                                                           '--brief', brief, *where), job.lead_env())
                self.assertEqual(code, 2, out + err)
                self.assertIn(REFUSED['tui'][kind] if backend == 'tui' else UNHANDED, err)


    @unittest.expectedFailure
    def test_f10_a_bot_fills_the_answer_by_its_placeholder(self):
        """F10: a question's `answer` and a gate's `deny` hold `<the owner's words>` shell-quoted, so the plain replace
        a bot makes (remote/events.md shows the placeholder as is) misses it, and the lead gets the placeholder."""
        for job in self.jobs:
            for event in [q['payload'] for q in job.queued() if q['payload'].get('state') in ('question', 'gate')]:
                command = event.get('answer') or event['deny']
                self.assertNotEqual(command.replace("<the owner's words>", ANSWER), command, f'{job.client}/{job.backend}')

    @unittest.expectedFailure
    def test_f11_the_finishing_turn_wakes_no_bot(self):
        """F11: finish removes the job's marker before the lead's turn ends, so that turn's own Stop is no longer a turn
        end of an open job: it reaches the bot as one more event after done."""
        job = self.fresh('f11', 'core', where='ssh')
        self.assertEqual(job.lead('finish', 'finish', job.job, SUMMARY)[0], 0)

        def stop(step, address):  # a Claude Stop from a terminal of the job, as its hook posts it; how many it queued
            before = len(job.queued())
            code, out, err = job.run(step, (BOT_SCRIPTS / 'herdr-event-post', 'source=claude', 'state=Stop',
                                            f'pane=hc:{job.key}/{address}'), job.base)
            self.assertEqual(code, 0, out + err)
            return len(job.queued()) - before
        finishing = stop('the finishing turn', job.address(Job.LEAD))
        self.assertEqual(stop('a later turn', 't9'), 1, 'control: a Stop in the closed job still reaches the bot')
        self.assertEqual(finishing, 0, 'the bot heard the finishing turn after its done')



class CodexDesktopTurn(unittest.TestCase):
    """The codex client's own turns, in the Codex desktop app, have no Herdr pane and no Core terminal: skipped, as
    ever, unless HERDR_EVENTS_FALLBACK_ROUTE names a route, then sent there as source codex-desktop (docs/CLIENTS.md)."""

    def test_the_codex_clients_own_turn_is_skipped_unless_a_fallback_route_is_set(self):
        import test_routes
        self.assertEqual(CLIENTS['codex']['where'], 'outside')
        relay = test_routes.Routes('test_a_bots_route_needs_no_default')
        relay.setUp()
        self.addCleanup(relay.doCleanups)
        relay.route('default', 'https://default.invalid/hook')
        relay.route('example', 'https://example.invalid/hook')
        self.assertIsNone(relay.codex_turn('desk-1'))
        url, event = relay.codex_turn('desk-2', HERDR_EVENTS_FALLBACK_ROUTE='example')
        self.assertEqual((url, event['source'], event['route']), ('https://example.invalid/hook', 'codex-desktop', 'example'))


if __name__ == '__main__':
    unittest.main()
