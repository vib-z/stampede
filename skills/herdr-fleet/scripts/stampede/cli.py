"""The parser (main) with every command's help, the dispatch (run) and the two commands that start agents on every
backend: new and start."""
import json, os, shlex, subprocess, sys
from pathlib import Path

from . import autoclose as autoclose_, base as base_, job as job_, hcapi as hcapi_, herdrapi as herdrapi_, agents as agents_, leads as leads_, owner as owner_, hooks as hooks_, tui as tui_, native as native_, \
    doctor as doctor_, check as check_, dashboard as dashboard_, settings as settings_, gates as gates_, out as out_, pstack as pstack_, setup as setup_, \
    rex as rex_, room as room_, update as update_


def start(job, agent, kind, pane, brief, model=None, effort=None, reports=(), yolo_in=None, cwd=None, tab=None, parent=None,
          outlive=False, program=(), room=None, targets=()):
    """Start one agent and record it in a TUI pane, a Rex pane or a Herdr Core terminal.
    A clean-room worker gets its brief and report inside the room and never the job folder."""
    from . import handed as handed_, relay as relay_
    brief = str(Path(brief).expanduser()) if brief else brief  # once: every check and read below takes this path
    backend = job_.backend(job)
    lead = backend != 'native' and agent == job_.roster(job)[1]  # a restarted lead keeps the lead's hooks
    if targets and not room:
        raise ValueError('--targeted-fix needs --clean-room DIR for a fresh worker')
    if room is not None:
        room_.check_start(backend, lead, kind, pane, cwd, yolo_in, program)
    if not lead and not program:
        agents_.check_worker(settings_.current(job), agent, kind, model, effort)
    if backend == 'native':  # it enters the room, or leaves one, under its queue lock once its own checks pass
        return native_.start(job, agent, kind, pane, brief, model, effort, reports, yolo_in, cwd, tab, parent, outlive, program, room, targets)
    if (tab and backend != 'rex') or parent or outlive or program:
        raise ValueError('--tab, --parent, --outlive-parent and a program after -- are for a native job (new --core)'
                         + ('; on a Rex job, --tab and --cwd place an agent' if backend == 'rex' else ''))
    owner_.require_approval(job)
    if not base_.NAME.fullmatch(agent):
        raise ValueError('agent names are <role>-<scope>, lowercase')
    if lead and backend == 'core' and kind not in agents_.RELAY_LEADS:
        raise ValueError(relay_lead(kind))
    if lead and backend == 'tui':
        tui_.check_kind(kind)
    if lead:  # a restarted lead keeps the lead model and effort of its CLI unless told otherwise
        model, effort = agents_.lead_model(kind, model, effort, job)
        agents_.check_lead_flags(kind, model, effort)
        agents_.check_lead_model(settings_.current(job), model)
    if not lead:
        check_brief(job, brief)
    if backend == 'rex':
        return start_rex(job, agent, kind, pane, brief, model, effort, reports, yolo_in, cwd, tab, lead, room, targets)
    if backend == 'core':
        if pane:
            return handed_.start_handed(job, agent, kind, pane, brief, model, effort, reports, yolo_in, cwd, lead)
        if lead and kind == 'codex':
            hcapi_.target(job)
            unsafe = hcapi_.typing_unsafe(timeout=hcapi_.hc_call(job))
            if unsafe:
                raise ValueError(typed_lead(kind) + unsafe)
        previous = agents_.lead_brief_for(job, agent, kind, brief) if lead else None
        try:
            return relay_.start_core(job, agent, kind, brief, model, effort, reports, yolo_in, cwd, lead)
        except BaseException:
            if previous is not None:  # nothing was recorded for the other CLI: its brief goes back
                Path(brief).write_text(previous)
            raise
    if cwd:
        raise ValueError('--cwd is for a Herdr Core job; on the Herdr TUI the agent starts in its --pane')
    if kind in ('hermes', 'kimi') and not lead:
        raise ValueError(f'{kind} runs only as a handed agent of a Herdr Core job (start --pane in a job made with new --core), '
                         'whose follower tells its turns; on a Herdr TUI job start it by hand')
    if room is not None and job_.profile_env(job):  # refuse before opening a shell, then check again on entry
        room_.checked_brief(job, room, brief)
        if targets:
            room_.check_fix(job, agent, room, reports, targets)
            room = Path(room).expanduser().resolve()
            room.mkdir(parents=True, exist_ok=True)
        else:
            tui_.pane_room(pane, room)
            room_.report_paths(room, reports)
    pane = tui_.profile_pane(job, pane, room if targets else None)
    yolo_in = tui_.pane_yolo(pane, yolo_in, lead)
    hooks = Path(job) / 'hooks' / (agent + '.json')  # its Stop hook's report path, and its room: back as they were on a refusal
    before = (room_.of(job, agent), hooks.read_text() if hooks.is_file() else None)
    if room is not None:
        tui_.pane_room(pane, room)
        _, brief, reports = room_.enter(job, agent, kind, room, brief, reports, targets)
    else:
        room_.leave(job, agent)
    previous = agents_.lead_brief_for(job, agent, kind, brief) if lead else None  # only once every check passed
    try:
        args = agents_.cli_args(job, agent, kind, model, effort, list(reports), lead=lead, yolo_in=yolo_in)
        herdrapi_.herdr('pane', 'rename', pane, agent)
        blocked = tui_.launch(agent, kind, pane, args)
    except BaseException as error:
        if previous is not None:  # the switch never happened: the brief goes back to the CLI agents.tsv and reopen.sh name
            Path(brief).write_text(previous)
        if getattr(error, 'started_nothing', False):  # Herdr refused the agent start: a live worker keeps its room and hooks
            room_.record(job, agent, before[0])
            if before[1] is None:
                hooks.unlink(missing_ok=True)
            else:
                hooks.write_text(before[1])
        raise
    snapshot = str(base_.SCRIPTS.parent.parent / 'grokbot-herdr/scripts/herdr-reopen-snapshot')
    subprocess.run([snapshot, 'record', str(job), agent, kind, str(brief), '--', *args], check=True)
    if blocked:
        out_.emit('BLOCKED', f'BLOCKED {agent}: clear the startup dialog, then stampede tell {job} {agent} "Read {brief}"',
                  agent=agent, pane=pane, retry=f'stampede tell {job} {agent} "Read {brief}"')
        return
    pointer = agents_.pointer(agent, brief)
    if lead and agents_.typed(kind):
        return tui_.type_pointer(job, agent, agent, brief, pointer, kind)
    owner_.tell(job, agent, pointer)


def relay_lead(kind):
    return (f'the lead of a --core --relay job runs on claude or codex, not {kind}: that path is kept as it was until it is '
            f'removed, so run a {kind} lead on Herdr Core without --relay, on Rex or on the Herdr TUI')


def check_brief(job, brief):
    """A worker's brief exists and has every section brief.sections names."""
    if not brief or not Path(brief).is_file():
        raise ValueError(f'brief {brief} does not exist' if brief else 'start needs --brief <file>')
    missing = agents_.missing_sections(Path(brief).read_text(), job)
    if missing:
        raise ValueError(f'brief {brief} is missing: {", ".join(missing)}; '
                         'fill them in on skills/herdr-fleet/references/brief.md and start again')


def typed_lead(kind):
    return f'a {kind.capitalize()} lead on Herdr Core gets its inbox typed into its terminal, and '


def start_rex(job, agent, kind, pane, brief, model, effort, reports, yolo_in, cwd, tab, lead, room=None, targets=()):
    """start on Rex: stampede opens the agent's pane in the job's session (rex.open_pane), its CLI running there in the
    repo, --cwd or its yolo worktree, with its brief pointer as its first prompt where its CLI takes one (leads.command),
    else typed in once it is idle. A worker is Claude or Codex; a lead is any agent. A restarted lead on another CLI gets
    its generated brief rewritten for it (lead_brief_for), and put back when the start fails."""
    if pane:
        raise ValueError('--pane is for the Herdr TUI: on a Rex job stampede opens the pane (--tab names its tab, --cwd its folder)')
    if not lead and kind not in ('claude', 'codex'):
        raise ValueError(f'{kind} is not built for Rex jobs yet: start claude or codex')
    folder = Path(cwd or yolo_in or room or job_.workdir(job)).expanduser().resolve()
    if yolo_in is not None and folder != Path(yolo_in).expanduser().resolve():
        raise PermissionError(f'--yolo-in {yolo_in} and --cwd {cwd} differ: a yolo worker starts in its own worktree')
    if room is None and not folder.is_dir():
        raise ValueError(f'{folder} is not a folder: --cwd takes the folder the agent starts in')
    tab = tab or 'lead'
    rex_.free(job, agent)  # before cli_args, which rewrites the agent's hooks: a refused start leaves a live one as it was
    agents_.cli(kind)  # a missing CLI is refused before the room is entered or the hooks are written
    if room is not None:
        folder, brief, reports = room_.enter(job, agent, kind, room, brief, reports, targets)
    else:
        room_.leave(job, agent)
    previous = agents_.lead_brief_for(job, agent, kind, brief) if lead else None
    try:
        args = agents_.cli_args(job, agent, kind, model, effort, list(reports), lead=lead, yolo_in=folder if yolo_in is not None else None)
        argv, typed = leads_.command(kind, args, agents_.pointer(agent, brief))
        pane = rex_.open_pane(job, agent, tab, folder, argv)
    except BaseException:
        if previous is not None:  # nothing opened for the other CLI: its brief goes back
            Path(brief).write_text(previous)
        raise
    job_.record(job, agent, kind, brief, args)
    block = pane.block
    read = rex_.registered(job, block)
    retry = f'stampede tell {job} {agent} "Read {brief}"'
    started = rex_.wait_started(pane, kind, worker=not lead)
    if not read:
        rex_.registered(job, block, rex_.LOOKS)
    if started == 'blocked':
        return out_.emit('BLOCKED', f'BLOCKED {agent}: Rex shows it at a dialog: clear it in its Rex pane (tab {tab}); '
                         + after_dialog(typed, retry), agent=agent, block=block, retry=retry)
    if started not in ('started', 'quiet'):
        return out_.emit('NO_STATUS', f'NO_STATUS {agent}: {no_status(started)}: look at its Rex pane (tab {tab}), and clear a '
                         f'startup dialog if one shows. If it then sits idle: {retry}', agent=agent, block=block, retry=retry)
    if typed and rex_pointer(job, agent, kind, agents_.pointer(agent, brief), retry):
        return 1
    unseen = rex_.unseen(agent, kind, started) if lead else ''
    if unseen:
        print(unseen)
    out_.emit('STARTED', f'STARTED {agent} (Rex pane {block}, tab {tab})', agent=agent, block=block, tab=tab,
              **({'unseen': unseen} if unseen else {}))


def rex_pointer(job, agent, kind, pointer, retry):
    """The brief pointer of an agent whose CLI takes no first prompt at start, typed into its pane now that it is idle
    (rex.send, past the focus rule as the deliverer is): 0, or 1 and a BLOCKED line with the tell that hands it over."""
    typed, said = rex_.send(job, agent, pointer, kind, lead=True)
    if typed:
        return 0
    out_.emit('BLOCKED', f'BLOCKED {agent}: its brief pointer did not go in ({base_.line(said)}); fix that, then {retry}',
              agent=agent, reason=base_.line(said), retry=retry)
    return 1


def after_dialog(typed, retry):
    """What a BLOCKED start says comes after the dialog. typed: its CLI took no first prompt, so its brief is still to go in."""
    return (f'its CLI takes no first prompt, so its brief has not reached it: then {retry}' if typed
            else f'its brief pointer is its first prompt. If it then sits idle: {retry}')


def no_status(state):
    """Why an agent Rex gave no ready status by START_WAIT is not said to be at a dialog."""
    return (f'no status yet after {rex_.START_WAIT}s' if not state else f'status {state} after {rex_.START_WAIT}s') + \
        ', which is no proof of a dialog: it may still be starting, or wait at a startup dialog that reports none (Codex at its trust screen)'


def new(ask_file, workspace, name=None, review=False, pane=None, fork=None, core=False, cwd=None, front=False, kind=None, app=False,
        relay=False, space=None, max_helpers=None, lead_model=None, lead_effort=None, no_gate=(), rex=False, rex_server='', dashboard=False, post_deploy=None):
    """Front door: make the job, start its lead with its hooks, print the lead's name.
    kind: the lead's CLI, claude (on claude-opus-5-5) or codex (on gpt-6.3-astra), recommended, or any other agent: one
    Herdr starts on the Herdr TUI, one whose CLI is on PATH on Rex and Herdr Core (leads.ROWS holds what stampede knows of
    each); with none, the setting lead.kind, else claude. A fork of a Claude chat takes a Claude lead only.
    The job folder is <jobs root>/jobs/<date>-<owner or local>-<slug>; the repo stays the agents' cwd, recorded in `workdir`.
    pane: an existing empty pane for the lead (a fresh workspace's root pane), whose tab becomes `lead`; else a new tab.
    fork: a Claude session id (the chat that planned the job); the lead starts as a fork of it and keeps that conversation.
    core: the whole job runs on Herdr Core, in cwd (default: the git root here). app: its lead and workers also carry
    the Herdr app's space and tab labels, so the app shows them (STAMPEDE_APP_SPACE=1 is the standing choice).
    front: the chat that runs this, outside Herdr, stays the owner's only contact; the lead posts to <job>/outbox for it.
    relay: a core job of the earlier kind (follower, inbox, hooks); else a core job is native (core_native.new), where
    space and max_helpers apply. no_gate: the gates switched off for this job (as --set gates.<name>=false).
    rex: the whole job runs on Rex, in a new session of its own in cwd (new_rex), on rex_server ('' for this computer's own)."""
    from . import relay as relay_
    if (space or max_helpers) and (relay or not core):
        raise ValueError('--space and --max-helpers are for a native job: new --core without --relay')
    flags = {'dev.post_deploy_full_suite': post_deploy, 'lead.kind': kind, 'helpers.max': max_helpers, **{'gates.' + name: False for name in no_gate}}

    def check(kind, settings):
        if kind != 'claude' and fork:
            raise ValueError(f'--fork forks a Claude chat, so it takes a Claude lead, not {kind}: drop --lead {kind}, or start without --fork')
        if core and relay and kind not in agents_.RELAY_LEADS:
            raise ValueError(relay_lead(kind))
        if not (core or rex):
            tui_.check_kind(kind)
        unsafe = core and agents_.typed(kind) and hcapi_.typing_unsafe(timeout=settings.get('timeouts.hc_call'))  # no job yet
        if unsafe:
            raise ValueError(typed_lead(kind) + unsafe)
        return kind

    def resolve(repo):  # every layer first: a repo's .stampede.toml may name the lead; --lead-model and --lead-effort
        settings = settings_.for_new(repo, flags)  # then set the pair of the lead's own CLI
        kind = check(settings.get('lead.kind'), settings)
        if lead_model or lead_effort:
            settings = settings_.for_new(repo, {**flags, f'lead.{kind}.model': lead_model, f'lead.{kind}.effort': lead_effort})
        agents_.check_lead_flags(kind, settings.get(f'lead.{kind}.model'), settings.get(f'lead.{kind}.effort'))
        agents_.check_lead_model(settings, settings.get(f'lead.{kind}.model'))
        return settings, kind

    def made(repo, code=None):
        """new ended well (exit 0), its lead launched: with pstack on and missing, the one line that says so. Never with
        a refusal, which stays one line, nor after a start that failed, whose line says nothing runs."""
        note = '' if code else pstack_.missing(settings, kind, repo)
        if note:
            print(note, file=sys.stderr)
        return code
    if rex:
        repo = job_.core_repo(cwd)
        settings, kind = resolve(repo)
        return made(repo, new_rex(ask_file, name, review, fork, repo, front, kind, settings, rex_server, dashboard=dashboard))
    if core:
        repo = repo_of(cwd)
        settings, kind = resolve(repo)
        if workspace or pane:
            raise ValueError('new --core takes --cwd <repo>, never --pane or --workspace: a Herdr Core job has no Herdr pane')
        if front and relay:
            raise ValueError('--front-door on Herdr Core is for a native job: drop --relay (a --core --relay job has no front door)')
        if not relay:
            return made(repo, native_.new(ask_file, name, review, fork, cwd, kind, space, max_helpers, front, settings, dashboard=dashboard))
        return made(repo, relay_.new_core(ask_file, name, review, fork, cwd, kind, app or os.environ.get('STAMPEDE_APP_SPACE') == '1',
                                          settings, dashboard=dashboard))
    if app:
        raise ValueError('--app-space is for new --core: it shows a Herdr Core job in the Herdr app; a Herdr TUI job has its panes')
    if fork is not None and not base_.SESSION.fullmatch(fork):
        raise ValueError(f'--fork takes a Claude session id (a UUID, such as $CLAUDE_CODE_SESSION_ID), not {fork!r}')
    ask = Path(ask_file).expanduser().read_text()
    try:  # the first words with Herdr: when it is not there, say so before anything is made, and name Core if it answers
        info = herdrapi_.herdr('pane', 'get', pane)['pane'] if pane else None
        # herdr 0.9.4's `workspace get` has no cwd: the workspace's first pane holds the project folder
        repo = Path(info['cwd'] if info else herdrapi_.herdr('pane', 'list', '--workspace', workspace)['panes'][0]['cwd']).expanduser()
    except herdrapi_.HerdrError as error:
        if error.code != 'server_not_running':
            raise
        raise herdrapi_.HerdrError(base_.line(error) + relay_.core_hint(), error.code) from None
    except ValueError as error:  # no herdr on PATH, or one that gave no answer
        raise ValueError(base_.line(error) + relay_.core_hint()) from None
    settings, kind = resolve(repo)
    ws_id = info.get('workspace_id', pane.split(':')[0]) if info else workspace
    owner = job_.starter(ws_id)
    if front and owner:
        raise ValueError(f'--front-door is for a chat outside Herdr, but workspace {ws_id} is owned by the bot {owner}: '
                         'a bot relays its own jobs (drop --front-door, or clear the tag with herdr-events-owner)')
    job, name = job_.new_folder(name or job_.slug(ask), owner)
    lead = job_.make_job(repo, job, ask, owner, review, name, front, dashboard=dashboard)
    settings_.save(job, settings)
    gates_.begin(job, settings, repo)
    if info:
        pane = tui_.profile_pane(job, pane, repo)
        herdrapi_.herdr('tab', 'rename', info['tab_id'], 'lead')
    else:
        pane = herdrapi_.herdr('tab', 'create', '--workspace', workspace, '--cwd', str(repo), '--label', 'lead', '--no-focus',
                               *tui_.env_flags(tui_.shell_env(job)))['root_pane']['pane_id']
    brief = job / 'briefs' / (lead + '.md')
    brief.parent.mkdir()
    brief.write_text(agents_.lead_brief(job, lead, owner, review, fork, front=front, kind=kind, dashboard=dashboard))
    args = agents_.cli_args(job, lead, kind, *agents_.lead_model(kind, job=job), [], lead=True)
    herdrapi_.herdr('pane', 'rename', pane, lead)
    blocked = tui_.launch(lead, kind, pane, (['--resume', fork, '--fork-session'] if fork else []) + args)
    # the reopen record leaves the fork out: a reopen resumes the lead's own session, not the planning chat
    subprocess.run([str(base_.SCRIPTS.parent.parent / 'grokbot-herdr/scripts/herdr-reopen-snapshot'), 'record', str(job), lead,
                    kind, str(brief), '--', *args], check=True)
    job_.mark_job(ws_id, job)
    if blocked:
        return made(repo, out_.emit('BLOCKED', f'BLOCKED {lead}: clear the startup dialog, then stampede tell {job} lead "Read {brief}"',
                                    agent=lead, lead=lead, job=str(job.absolute()), retry=f'stampede tell {job} lead "Read {brief}"'))
    pointer = f'You are {lead}. Read {brief} and do everything it says.'
    if agents_.typed(kind) and tui_.type_pointer(job, lead, 'lead', brief, pointer, kind):
        return 1
    if kind == 'claude':
        owner_.tell(job, lead, pointer)
    out_.emit('STARTED', lead + ' ' + str(job), agent=lead, lead=lead, job=str(job.absolute()))
    made(repo)


def new_rex(ask_file, name, review, fork, repo, front, kind, settings, server, dashboard=False):
    """new on Rex (docs/REX.md): the session takes the job name. Append -<bot slug> for a bot unless already present.
    The lead runs in the repo in tab lead, with its brief pointer as its first prompt where its CLI takes one (leads.command),
    else typed in once it is idle; nothing is typed into a shell. A lead other than Claude gets each new inbox line typed
    into its pane by the deliverer (tui.deliver). A bot's
    job (HERDR_EVENTS_OWNER, as on Core: there is no workspace to tag) gets the owner tag rex-<key>, which routes its
    events to that bot. A bot's job with --front-door and a Rex that is not running are refused before anything is made."""
    owner = job_.starter('')
    if owner and front:
        raise ValueError(f'--front-door is for a chat outside Herdr and Rex, but this job is the bot {owner}\'s '
                         '(HERDR_EVENTS_OWNER): a bot relays its own jobs, so drop --front-door')
    if fork is not None and not base_.SESSION.fullmatch(fork):
        raise ValueError(f'--fork takes a Claude session id (a UUID, such as $CLAUDE_CODE_SESSION_ID), not {fork!r}')
    leads_.program(kind)  # a CLI that is not on PATH, like a Rex that is not running, is said before anything is made
    rex_.here(server)  # a Rex that is not there, not running, or on another computer, is said before anything is made
    ask = Path(ask_file).expanduser().read_text()
    job, name = job_.new_folder(name or job_.slug(ask), owner)
    lead = job_.make_job(repo, job, ask, owner, review, name, front, dashboard=dashboard)
    (job / 'backend').write_text('rex\n')
    job_.mark_job(rex_.key(job), job)  # open until finish: the push hook stops its agents' pushes to the default branch
    if owner:
        job_.tag_owner(job, rex_.key(job), owner)
    settings_.save(job, settings)
    gates_.begin(job, settings, repo)
    label = name if not owner or name.endswith(f'-{owner}') else f'{name}-{owner}'
    brief = job / 'briefs' / (lead + '.md')
    brief.parent.mkdir()
    brief.write_text(agents_.lead_brief(job, lead, owner, review, fork, front=front, kind=kind, rex=label, dashboard=dashboard))
    args = agents_.cli_args(job, lead, kind, *agents_.lead_model(kind, job=job), [], lead=True)
    pointer = f'You are {lead}. Read {brief} and do everything it says.'
    argv, typed = leads_.command(kind, [*(['--resume', fork, '--fork-session'] if fork else []), *args], pointer)
    pane = rex_.open_session(job, server, label, repo, lead, argv)
    job_.record(job, lead, kind, brief, args)  # the reopen record leaves the fork out, as on the TUI
    block = pane.block
    read = rex_.registered(job, block)
    session = pane.session
    print(f'in the Rex session {label} ({session}): open it in the Rex app to watch', flush=True)
    retry = f'stampede tell {job} lead "Read {brief}"'
    started = rex_.wait_started(pane, kind)
    if not read:
        rex_.registered(job, block, rex_.LOOKS)
    if started == 'blocked':
        return out_.emit('BLOCKED', f'BLOCKED {lead}: Rex shows it at a dialog: clear it in the Rex session {label}, tab lead; '
                         + after_dialog(typed, retry), agent=lead, lead=lead, job=str(job.absolute()), session=session, retry=retry)
    if started not in ('started', 'quiet'):
        return out_.emit('NO_STATUS', f'NO_STATUS {lead}: {no_status(started)}: look at the Rex session {label}, tab lead, and clear a '
                         f'startup dialog if one shows. If it then sits idle: {retry}',
                         agent=lead, lead=lead, job=str(job.absolute()), session=session, retry=retry)
    if typed and rex_pointer(job, lead, kind, pointer, retry):
        return 1
    unseen = rex_.unseen(lead, kind, started)
    if unseen:
        print(unseen)
    out_.emit('STARTED', lead + ' ' + str(job), agent=lead, lead=lead, job=str(job.absolute()), session=session,
              **({'unseen': unseen} if unseen else {}))


GROUPS = (  # the top-level help, in the order an agent meets the commands; hook and the _ commands stay out of it
    ('start a job', (('new', 'make a job folder and start its lead'),)),
    ('work in it', (('start', 'start a worker (or a restarted lead) in the job'),
                    ('tell', 'send a message to an agent of the job'),
                    ('ask', 'ask the owner a question, or a gate: one exact action, yes or no'),
                    ('post', "put an item for the owner in the job's outbox"),
                    ('wait', 'a front door: wait for the next outbox item'),
                    ('next', 'a native job: start what waits in the queue'),
                    ('tree', 'a native job: its agents as Herdr Core holds them'))),
    ('gates', (('approve', "record the owner's yes to the plan"),
               ('approve-gate', "a bot: record the owner's yes to one gate"),
               ('gate-ok', 'exit 0 only when a gate has the owner\'s yes at this commit'),
               ('cancel', 'stop a question still waiting on the phone'),
               ('merge', 'merge a PR at its reviewed commit, past the merge gate'))),
    ('end and return', (('finish', 'tell the owner where the job ended, in one line'),
                        ('snapshot', 'a native job: save how to reopen it'),
                        ('reopen', 'a native job: start again what is not live'),
                        ('close', "a native job: end an agent's subtree, or the whole job"))),
    ('watch your jobs', (('dashboard', 'your jobs on a live Faceplate board, or as text'),)),
    ('settings', (('setup', 'ask your default preferences for new jobs, and save them'),
                  ('config', 'config show: every setting, and the layer that set it; config set backend: your default'))),
    ('the machine', (('doctor', 'check this machine and this checkout, with the fix for each problem'),
                     ('check', "run this checkout's fast tests (--full: all of them)"),
                     ('update', 'update this checkout to the latest release'))),
)
SUMMARY = {name: text for _, commands in GROUPS for name, text in commands}
TOP = ('Run a team of AI agents on one job: a lead plans, workers build in their own panes or terminals, a reviewer\n'
       'checks, and the owner answers questions and gates from a chat or a phone.\n\ncommands:\n'
       + '\n'.join(f'  {group}:\n' + '\n'.join(f'    {name:<13} {text}' for name, text in commands) for group, commands in GROUPS))
TOP_EPILOG = '''start a job:
  stampede new --file ask.md                    on the Herdr TUI (the default): inside Herdr, the lead gets a tab
                                                of this workspace; outside it, pass --workspace or --pane
  stampede new --core --file ask.md --cwd .     on Herdr Core, only when asked: --core or the setting backend
  stampede new --rex --file ask.md --cwd .      on Rex (a preview), only when asked: --rex or the setting backend
Each command takes the job folder new prints. `stampede <command> --help` has its flags and examples;
USING.md in the stampede checkout has the whole flow.'''
EXAMPLES = {
    'new': '''examples:
  stampede new --file ask.md
  stampede new --file ask.md --dashboard     # ask for a Faceplate board tailored to this job
  stampede new --file ask.md --lead-model claude-fable-5-2 --lead-effort xhigh
  stampede new --core --file ask.md --cwd ~/code/app --lead codex
  stampede new --core --file ask.md --cwd ~/code/app --front-door     # a chat outside Herdr runs it, on Herdr Core
  stampede new --rex --file ask.md --cwd ~/code/app     # on Rex, only when asked''',
    'start': '''examples:
  stampede start <job> build-api --brief <job>/briefs/build-api.md --pane w1:p3     # the role build: its kind, model, effort
  stampede start <job> review-api --brief <job>/briefs/review-api.md     # a Core job: the role review
  stampede start <job> build-api --kind codex --brief <job>/briefs/build-api.md --model gpt-6.2-sol --effort medium
  stampede start <job> lint-web -- npm run lint     # a native job: any program
  stampede start <job> design-a --kind claude --brief <job>/briefs/design-a.md --clean-room ~/code/rooms/a     # Rex or Core''',
    'tell': '''examples:
  stampede tell <job> lead "the owner says: ship it"
  stampede tell <job> build-api "Read <job>/briefs/build-api.md again: the Done when changed"''',
    'ask': '''examples:
  stampede ask <job> "Which database?" --option Postgres --option SQLite
  sha=$(gh pr view 12 --json headRefOid -q .headRefOid)     # the PR's head: the commit the owner says yes to
  stampede ask <job> --gate --kind merge "merge PR 12" --sha "$sha" --pr 12''',
    'post': '''examples:
  stampede post <job> "PLAN READY" --file <job>/plan.md
  stampede post <job> "the login page, before and after" --file before.png --file after.png''',
    'wait': '''example:
  stampede wait <job> --timeout 600     # run it in the background; it returns with each new item''',
    'next': 'example:\n  stampede next <job>',
    'tree': 'examples:\n  stampede tree <job>\n  stampede tree <job> --json',
    'approve': 'example:\n  stampede approve <job> --by owner\n  stampede approve <job> --item 2 --by "owner in chat: \'yes\'"   # a bot\'s or a front door\'s job',
    'approve-gate': '''example (run the approve line the gate event carries, as given):
  stampede approve-gate <job> 0123456789ab --sha <40 hex> --by owner --digest <digest>''',
    'gate-ok': '''example (one commit for the check and the act, so a later push cannot slip in):
  sha=$(gh pr view 12 --json headRefOid -q .headRefOid)
  stampede gate-ok <job> 0123456789ab --sha "$sha"     # a merge: stampede merge checks it itself''',
    'cancel': 'example:\n  stampede cancel <job> 0123456789ab',
    'merge': '''example (the review report carries Status: PASS and Reviewed: <that sha> in its first 10 lines):
  sha=$(gh pr view 12 --json headRefOid -q .headRefOid)
  stampede merge <job> 12 --sha "$sha" --review <job>/reports/review-api.md --gate 0123456789ab''',
    'finish': 'example:\n  stampede finish <job> "PR 12 merged; the report is <job>/reports/lead.md"',
    'snapshot': 'example:\n  stampede snapshot <job>',
    'reopen': 'examples:\n  stampede reopen <job>\n  stampede reopen <job> --fresh',
    'close': 'examples:\n  stampede close <job> build-api\n  stampede close <job>     # the whole job',
    'dashboard': '''examples:
  stampede dashboard            # the live board in Faceplate; without it, the jobs as text
  stampede dashboard --text     # the jobs as text, one line each
  stampede dashboard --json     # the document the board reads
  stampede dashboard <job>      # that job's own board: what it waits on, its agents, reports and lines''',
    'doctor': 'examples:\n  stampede doctor\n  stampede doctor --core --json',
    'check': 'examples:\n  stampede check\n  stampede check --full',
    'setup': '''examples:
  stampede setup                                  # asks each question; Enter keeps the answer shown
  stampede setup --defaults                       # no questions: on a new machine, a settings file with every default
  stampede setup --defaults --pstack no --review each --yes   # no questions: these two answers, saved''',
    'config': '''examples:
  stampede config show
  stampede config show --json
  stampede config show --job <job>''',
}
JOB = 'the job folder (new prints it)'
def repo_of(cwd=None):
    """The folder whose .stampede.toml applies: cwd, else the git root of the current folder; None outside a repo."""
    if cwd:
        return Path(cwd).expanduser().resolve()
    top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    return Path(top.stdout.strip()) if top.returncode == 0 else None


# the commands of a job that --json turns into one object (out.py); setup and config set get one too; tree, doctor, check
# and config show print their own
JSON = ('new', 'start', 'tell', 'ask', 'post', 'wait', 'finish', 'next', 'snapshot', 'reopen', 'close', 'approve', 'approve-gate',
        'gate-ok', 'cancel', 'merge')


def subcommand(argv):
    """(index, name) of the subcommand: the first word after any --json. Any other flag before it, -h and --help
    included, means none: argparse then gives the top-level help or its refusal, and nothing is dispatched."""
    for i, word in enumerate(argv):
        if word != '--json':
            return (None, None) if word.startswith('-') else (i, word)
    return None, None


def main(argv):
    """argparse owns --json; whether to wrap the whole call in one object, its own usage error included, is decided
    before it parses: --json as a word before any -- (out.asks), on a command in JSON."""
    at, name = subcommand(argv)
    if out_.asks(argv) and (name is None or name in JSON or name == 'setup' or argv[at:at + 2] == ['config', 'set']):
        return out_.as_json(name, lambda: parse_and_run(argv))
    return parse_and_run(argv)


def parse_and_run(argv):
    import argparse
    form = argparse.RawDescriptionHelpFormatter
    parser = argparse.ArgumentParser(prog='stampede', usage='stampede <command> [<args>]', description=TOP, epilog=TOP_EPILOG,
                                     formatter_class=form)
    sub = parser.add_subparsers(dest='cmd', metavar='<command>', help=argparse.SUPPRESS)
    sub.required = True

    def json_flag(p, text='print one JSON object instead of the lines (docs/CLI-JSON.md)'):
        """--json, before or after the command: one dest, and a subcommand's own default never undoes the top level's."""
        p.add_argument('--json', action='store_true', default=argparse.SUPPRESS, help=text)
    parser.add_argument('--json', action='store_true', help='with a command: print one JSON object (docs/CLI-JSON.md)')

    def command(name, description=None):
        return sub.add_parser(name, description=description or SUMMARY[name][0].upper() + SUMMARY[name][1:] + '.',
                              epilog=EXAMPLES.get(name), formatter_class=form)

    p = command('new', 'Make a job folder and start its lead. On the Herdr TUI (the default) the lead gets a tab of this\n'
                       'workspace (or --workspace, --pane). On Herdr Core, only when asked (--core, or the setting backend), the\n'
                       'whole job runs there. The folder is <jobs_root>/jobs/<date>-<owner or local>-<name>. Prints the lead\'s name and the folder.')
    p.add_argument('--file', required=True, help='the ask: a file with what the job is for')
    p.add_argument('--workspace', help='the Herdr workspace for the lead\'s tab (default: $HERDR_WORKSPACE_ID; Herdr TUI only)')
    p.add_argument('--core', action='store_true', help='run the job on Herdr Core (hc) in --cwd: every agent is a Core terminal and '
                   'nothing is handed to a Herdr TUI pane (that is --core --relay)')
    p.add_argument('--rex', action='store_true', help='run the job on Rex (a preview), only when asked: a new Rex session of its own '
                   'in --cwd, the lead in its tab lead, each worker in a pane (docs/REX.md)')
    p.add_argument('--rex-server', metavar='SERVER', help='on Rex: the Rex server the job runs on, as rex -S takes it (a host label, '
                   'unix:///<socket>, host:port, ssh://host); it must run on this computer (default: REX_SERVER, else this '
                   'computer\'s own)')
    p.add_argument('--cwd', help='on Herdr Core or Rex: the repo the agents work in (default: the git root of the current folder)')
    p.add_argument('--name', help='the job\'s short name (default: made from the ask); the lead is lead-<name>')
    p.add_argument('--dashboard', action='store_true', help='make a Faceplate board for this job and have the lead add relevant panels '
                   '(default: no board). Open it with stampede dashboard <job>')
    p.add_argument('--review', action='store_true', help='the owner sees the plan first: no worker starts before stampede approve')
    p.add_argument('--pane', help="the lead's pane (with account folders, split beside it). Its tab becomes lead")
    p.add_argument('--fork', metavar='SESSION_ID', help='start the lead as a fork of this Claude session (the chat that planned the job)')
    p.add_argument('--front-door', action='store_true', help='a chat outside Herdr stays the owner\'s only contact: the lead posts to <job>/outbox '
                   'and the chat reads it with stampede wait (with --core: a native job only, not --relay)')
    p.add_argument('--lead', metavar='KIND', help='the lead\'s CLI: claude (claude-opus-5-5) or codex (gpt-6.3-astra), recommended, or '
                   'any other agent: one Herdr starts on the Herdr TUI (herdr agent start --help lists them), one whose CLI is on PATH '
                   'on Rex and Herdr Core; default: the setting lead.kind ($FLEET_LEAD_KIND), else claude. --core --relay takes '
                   'claude or codex; --fork takes claude only')
    p.add_argument('--lead-model', help='the lead\'s model (the setting lead.<its CLI>.model); for a CLI stampede has no model flag '
                   'for, put its own flag in the setting lead.<its CLI>.args instead')
    p.add_argument('--post-deploy-full-suite', action=argparse.BooleanOptionalAction, default=None,
                   help='ask the lead for the full suite after an approved deploy (default: a smoke check only)')
    p.add_argument('--lead-effort', help='the lead\'s reasoning effort (the setting lead.<its CLI>.effort; default xhigh for claude '
                   'and codex), where stampede knows the CLI\'s effort flag')
    p.add_argument('--app-space', action='store_true', help='with --core --relay: label the lead and workers for the Herdr app '
                   '(herdr.space, herdr.tab), so it shows the job in a space; a native job always carries them')
    p.add_argument('--relay', action='store_true', help='with --core: the earlier Core job (a follower, inbox files, hooks), which hands '
                   'cursor, hermes or kimi to Herdr TUI panes with start --pane')
    p.add_argument('--space', help='with --core: the space\'s name (default: the job\'s name)')
    p.add_argument('--max-helpers', type=int, help='with --core: helpers running at once (default: the setting helpers.max, 12)')
    p.add_argument('--set', action='append', default=[], metavar='KEY=VALUE', help='a setting for this job, such as helpers.max=6 or profile.codex=~/.codex-work (repeatable)')
    p.add_argument('--no-gate', action='append', default=[], metavar='NAME', help='switch this gate off for this job only, as '
                   '--set gates.<name>=false (repeatable; logged in <job>/gates.log): ' + ', '.join(gates_.names()))
    p = start_parser = command('start', 'Start a worker in the job, or restart its lead: its brief pointer is its first message.\n'
                                        'Kinds: on a Herdr TUI job claude, codex or cursor; on a --core --relay job claude or codex in a\n'
                                        'Core terminal, and cursor, hermes or kimi handed to a Herdr TUI --pane; on a native job\n'
                                        '(new --core) claude or codex, and any other CLI or program after --; on a Rex job claude or\n'
                                        'codex. A restarted lead takes what new takes on its backend: on the Herdr TUI any agent Herdr\n'
                                        'starts, on Rex any agent whose CLI is on PATH.')
    p.add_argument('job', help=JOB)
    p.add_argument('agent', help='its name, <role>-<scope> in lowercase, such as build-api')
    p.add_argument('--kind', help='its CLI: claude, codex, cursor, hermes or kimi for a worker (see above for where each runs; a lead: see above); default: the '
                   'setting roles.<role>.kind, the role being the name up to its first -, else roles.default.kind')
    p.add_argument('--pane', help='the Herdr TUI pane (with account folders, split beside it). In a --core --relay job, the pane a cursor, hermes or kimi '
                   'agent is handed to')
    p.add_argument('--brief', help='its brief file (a worker\'s needs the sections of skills/herdr-fleet/references/brief.md)')
    p.add_argument('--tab', help='workstream tab (default: lead on Rex, main on native Core)')
    p.add_argument('--parent', help='a native job: the agent it runs under (default: the caller, else the lead)')
    p.add_argument('--outlive-parent', action='store_true', help='a native job: keep it running when its parent ends')
    p.add_argument('--cwd', help='a Herdr Core job: the folder the agent starts in (default: the repo)')
    p.add_argument('--targeted-fix', action='append', metavar='FILE', default=[],
                   help='copy this repo-relative file into a fresh --clean-room for one fix and a smoke check '
                   '(repeat for each file, default effort low, override with --effort, report in REPORT.md)')
    p.add_argument('--clean-room', metavar='DIR', help='a worker that starts in DIR, an empty folder outside every repo, '
                   'with its brief and any --targeted-fix copies, no job folder (a claude or codex worker on the Herdr TUI, Rex or '
                   'a native job; TUI: --pane in DIR or a split beside it for a profiled fix; not with --cwd or --yolo-in)')
    p.add_argument('--model', help='its model (default: the role\'s, roles.<role>.model, when the kind is the role\'s; a restarted '
                   'lead keeps the lead\'s)')
    p.add_argument('--effort', help='its reasoning effort, where the CLI takes one (default: the role\'s, as for --model: '
                   'medium for built-in roles, dev.fix_effort for --targeted-fix)')
    p.add_argument('--report', action='append', default=[], help='a report it must write before it may stop, such as reports/build-api.md in the job folder (repeatable: any one will do)')
    p.add_argument('--yolo-in', metavar='WORKTREE', help='a worker in its own git worktree: no-checks mode, never the lead')
    p.add_argument('--set', action='append', default=[], metavar='KEY=VALUE', help='a setting for this start only, such as '
                   'lead.codex.effort=high (repeatable)')
    p = command('tell', 'Send a message to an agent of the job (lead names the lead). A Claude agent or the lead of a Herdr TUI\n'
                        'or --relay job reads it from its inbox file; every other agent gets it typed into its pane or terminal.')
    p.add_argument('job', help=JOB); p.add_argument('agent', help='the agent\'s name, or lead')
    p.add_argument('text', nargs='+', help='the message')
    p = command('ask', 'Ask the owner a question and return at once: the answer comes to the lead\'s inbox (a native job:\n'
                       'its terminal). With --gate, ask for a yes or no to one exact action at one commit.')
    p.add_argument('job', help=JOB)
    p.add_argument('--option', action='append', default=[], help='one answer to choose from (repeatable; not with --gate)')
    p.add_argument('question', nargs='+', help='the question, or with --gate the action')
    p.add_argument('--gate', action='store_true', help='a gate: one exact action at one commit, yes or no')
    p.add_argument('--sha', help='with --gate: the full commit id it is about'); p.add_argument('--pr', type=int, help='with --gate: the PR number')
    p.add_argument('--kind', choices=gates_.names(), help='with --gate: which gate it is; stampede merge takes only a merge gate, '
                   'and a job\'s push to the default branch only a push_default_branch gate')
    p = command('post', 'Put an item for the owner in <job>/outbox/<n>.md, with its files copied beside it. A job a bot\n'
                        'started also sends that bot the item; a front door reads it with stampede wait.')
    p.add_argument('job', help=JOB); p.add_argument('text', nargs='+', help='the item\'s text')
    p.add_argument('--file', action='append', default=[], help='a file to send with it (repeatable)')
    p = command('wait', 'A front door\'s wait: return with every outbox item not shown yet, or when the lead sits at a\n'
                        'question card (a native job: BLOCKED when Core says it waits at a dialog), or LEAD_GONE.\n'
                        'Exit 0 with output, 3 when nothing came in --timeout seconds.')
    p.add_argument('job', help=JOB)
    p.add_argument('--timeout', type=int, help='seconds (default: the setting timeouts.wait, 3600); exit 3 when nothing came')
    for verb in ('next', 'snapshot'):
        command(verb).add_argument('job', help=JOB)
    p = command('tree'); p.add_argument('job', help=JOB); json_flag(p, 'one JSON document')
    p = command('reopen', 'A native job: start what is not live, parents first. A finished job reopens for reading only.')
    p.add_argument('job', help=JOB)
    p.add_argument('--fresh', action='store_true', help='every Claude agent starts a new session with its brief')
    p.add_argument('--prompt', action='store_true', help='each resumed helper is told its parent\'s new address')
    p.add_argument('--rerun-programs', action='store_true', help='run programs that did not exit 0 again')
    p = command('close'); p.add_argument('job', help=JOB)
    p.add_argument('agent', nargs='?', help='the agent whose subtree ends (default: the whole job)')
    p = command('approve', 'Record the owner\'s yes to the plan as it stands (plan.md), then wake the lead. Run it after the\n'
                           'owner said yes, and again after any change to the plan.')
    p.add_argument('job', help=JOB); p.add_argument('--by', required=True, help='who said yes')
    p.add_argument('--item', help='the outbox item whose plan the owner said yes to (required in a bot\'s or a front door\'s job)')
    p = command('approve-gate', 'A bot, outside Herdr: record the owner\'s yes, said in its chat, to one gate at one commit.')
    p.add_argument('job', help=JOB); p.add_argument('gate', help='the gate\'s id (12 hex)')
    p.add_argument('--sha', required=True, help='the full commit id the yes is for'); p.add_argument('--by', required=True, help='who said yes')
    p.add_argument('--digest', help='the gate as it was asked, from the approve command the bot was handed')
    p = command('gate-ok', 'The lead\'s check before it acts: exit 0 only when the owner\'s yes to this gate is recorded at\n'
                           'this very commit.')
    p.add_argument('job', help=JOB); p.add_argument('gate', help='the gate\'s id (12 hex)')
    p.add_argument('--sha', required=True, help='the full commit id about to be acted on')
    p = command('cancel'); p.add_argument('job', help=JOB); p.add_argument('ident', help='the question\'s id (ASKED prints it)')
    p = command('merge', 'Merge a PR at the commit its review passed: the report must say Status: PASS and Reviewed: <sha> in its\n'
                         'first 10 lines and the PR\'s head must be that sha; with the merge gate on (gates.merge), --gate must\n'
                         'hold the owner\'s yes at it. Exit 0 merged, 2 refused (the line says what to do), 1 when gh failed.')
    p.add_argument('job', help=JOB); p.add_argument('pr', type=int, help='the PR number')
    p.add_argument('--sha', required=True, help='the full commit id the review passed')
    p.add_argument('--review', required=True, help='the reviewer\'s report file')
    p.add_argument('--gate', help='the merge gate\'s id (12 hex), approved at --sha')
    p = command('finish', 'Tell the owner where the job ended, in one line: one done event, sent once. Questions still\n'
                          'waiting on the phone are cancelled.')
    p.add_argument('job', help=JOB); p.add_argument('summary', nargs='+', help='one line on where the job ended')
    p = command('dashboard', 'Your stampede jobs on a live Faceplate board (dashboards/stampede.toml in this checkout): the jobs\n'
                             'waiting on your yes, then each recent job with its state and newest line. With a job, that job\'s own\n'
                             'board shows its gates, agents, reports and newest lines. Opening it creates <job>/dashboard.toml\n'
                             'if missing. Use new --dashboard to have the lead add panels for the job from the start.\n'
                             'Without faceplate on PATH or with dashboard.app = "text", the same details print as text.\n'
                             'Text and JSON never create a board. Exit 0, 2 for an invalid job folder. Once Faceplate opens,\n'
                             'its own exit code.')
    p.add_argument('job', nargs='?', help='a job folder: its own board (default: every job)')
    p.add_argument('--text', action='store_true', help='print as text and never open the board')
    json_flag(p, '{"ok": true, "jobs_root", "jobs": [...]}, or with a job one job: the document the board reads (docs/DASHBOARD.md)')
    p = command('doctor', 'Check this machine and this checkout: one line per check, ok, warn or PROBLEM with its fix.\n'
                          'Exit 1 when any line is a PROBLEM.')
    p.add_argument('--core', action='store_true', help='check Herdr Core only (passed to herdr-doctor)')
    p.add_argument('--tui', action='store_true', help='check the Herdr TUI only (passed to herdr-doctor)')
    p.add_argument('--rex', action='store_true', help='check Rex only (passed to herdr-doctor)')
    json_flag(p, '{"ok": bool, "checks": [{"name", "level", "text", "fix"}]}')
    p = command('check', 'Run the fast part of this checkout\'s unit tests (under 15 seconds) in a scratch HOME, with no herdr or hc\n'
                         'on PATH, so nothing reaches a live job. One line per test module, then the total. Exit 0 or 1.')
    p.add_argument('--full', action='store_true', help='run the whole suite (minutes)')
    json_flag(p, '{"ok": bool, "tests": n, "seconds": s, "modules": [...]}')
    p = command('setup', 'Ask your default preferences for new jobs and save them in your own settings file (stampede config show\n'
                         'names it). At a terminal it asks each question below that has no flag; Enter keeps the answer shown.\n'
                         'With --defaults, or with no terminal, it asks nothing. Only an answer that differs from your settings\n'
                         'is written, and every other line of the file is kept. A file you already have changes only after the\n'
                         'change is shown and you type yes at the last prompt, or pass --yes. Exit 0 saved or nothing to change,\n'
                         '2 refused (the line says why).')
    for q in setup_.QUESTIONS:
        p.add_argument('--' + q.name, metavar='ANSWER', help=f'{q.about}: {q.takes}')
    p.add_argument('--defaults', action='store_true', help='ask nothing: every question with no flag keeps its answer '
                   '(on a new machine, the default)')
    p.add_argument('--yes', action='store_true', help='save a change to a settings file you already have without asking')
    json_flag(p)
    p = command('config', 'The settings: config show prints every setting as key = value (source), the source being the layer\n'
                          'that set it (default, user, repo, env:<NAME>, flag or set), then the environment-only variables,\n'
                          'then any problems. Exit 1 when the config has problems.')
    p = p.add_subparsers(dest='action', metavar='show|set')
    p.required = True
    s = p.add_parser('set', description='Set your default backend in your own config file (stampede config show names it):\n'
                     'tui (the Herdr TUI, the default), core (Herdr Core) or auto. It takes backend only.',
                     epilog='examples:\n  stampede config set backend core\n  stampede config set backend tui', formatter_class=form)
    s.add_argument('key', help='backend')
    s.add_argument('value', help='tui, core, rex or auto')
    json_flag(s)
    p = p.add_parser('show', description='Every setting and the layer that set it; exit 1 when the config has problems.',
                     epilog=EXAMPLES['config'], formatter_class=form)
    json_flag(p, '{"values", "sources", "files", "environment", "problems"}')
    p.add_argument('--job', help='a job folder: the settings it saved at new (else the repo is the git root here)')
    p = sub.add_parser('prepush'); p.add_argument('remote'); p.add_argument('url', nargs='?')
    p = sub.add_parser('hook'); p.add_argument('action'); p.add_argument('job'); p.add_argument('--agent', required=True)
    p.add_argument('payload', nargs='?', help="Codex's notify JSON, passed as the last argument; other hooks read stdin")
    p = sub.add_parser('_reopen'); p.add_argument('job')
    p.add_argument('--lead', action='store_true', help='only the follower and the lead')
    p.add_argument('--prompt', action='store_true', help='a restarted Codex worker gets its brief pointer again')
    p.add_argument('--fresh', action='store_true', help='each agent it starts begins a new session with its brief')
    p = sub.add_parser('_reopen-check'); p.add_argument('job'); p.add_argument('tabs', nargs='*')
    p.add_argument('--snapshot-lead', default='')
    for name in JSON:
        json_flag(sub.choices[name])
    sub.add_parser('_deliver').add_argument('job')
    sub.add_parser('_wake').add_argument('job')
    sub.add_parser('_autoclose').add_argument('job')
    p = sub.add_parser('_mcp-skip'); p.add_argument('job'); p.add_argument('address')  # native.launch: a new Claude helper
    sub.add_parser('_rex-event')  # rex-watch.lua hands it one event as JSON on stdin
    sub.add_parser('_rex-watch')  # herdr-event-rex: the watcher of every open Rex job
    p = sub.add_parser('_ask'); p.add_argument('job'); p.add_argument('--command'); p.add_argument('--option', action='append', default=[])
    p.add_argument('--gate')
    p.add_argument('--ident', help='this question\'s id: names its waiter, so cancel signals only that process')
    p.add_argument('question', nargs='+')
    if not argv:
        parser.print_help(sys.stderr)
        return 2
    at, name = subcommand(argv)
    if name == 'update':  # scripts/stampede runs it first; this is the same command under fleet-job's own entry
        return subprocess.run([sys.executable, '-I', str(base_.SCRIPTS.parents[2] / 'scripts/stampede_update.py'), *argv[at + 1:]]).returncode
    if name is not None and name not in sub.choices:  # argparse would list hook and the _ commands too
        parser.error(f'{name!r} is no stampede command: stampede --help lists them')
    program = []
    if name == 'start' and '--' in argv[at + 1:]:  # a native job: a program after --; cut here, since argparse before 3.13
        cut = argv.index('--', at + 1)             # loses it when a flag stands between the name and the --
        argv, program = argv[:cut], argv[cut + 1:]
    a = parser.parse_args(argv)
    a.program = program
    try:
        if a.cmd == 'new':
            ask = Path(a.file).expanduser()
            if not ask.is_file():
                raise ValueError(f'the ask file {a.file} does not exist: write what the job is for in it, then run new again')
        elif a.cmd not in ('hook', '_reopen-check') and getattr(a, 'job', None) is not None:
            require_job(a.job)
    except ValueError as error:
        out_.refuse('stampede ' + a.cmd + ': ' + base_.line(error))
        return 2
    if getattr(a, 'job', None) and a.cmd != 'hook':
        out_.fact(job=str(Path(a.job).expanduser().absolute()))
    if a.cmd == 'start' and job_.backend(a.job) != 'native':
        missing = [flag for flag, value in (('--brief', a.brief), ('--pane', a.pane or job_.backend(a.job) in ('core', 'rex')))
                   if not value]
        if missing:
            start_parser.error('the following arguments are required: ' + ', '.join(missing))
    try:
        return run(a)
    except (ValueError, PermissionError) as error:
        if a.cmd == 'hook':  # a hook's exit 2 blocks or wakes Claude; keep a hook's error a plain failure
            raise
        out_.refuse('stampede ' + a.cmd + ': ' + base_.line(error), error.command if isinstance(error, base_.Retry) else None)
        return 2
    except (hcapi_.HcError, herdrapi_.HerdrError, rex_.RexError, OSError) as error:  # Herdr, Core, Rex or a program failed: one line
        out_.refuse('stampede ' + a.cmd + ': ' + base_.line(error))
        return 1


def require_job(job):
    """Every command but new and hook: the job folder exists and is one (new writes lead and ask.md; either will do, so a
    job that lost one can still be finished or reopened), before anything reads its backend."""
    path = Path(job).expanduser()
    if not path.is_dir():
        raise ValueError(f'job folder not found: {job}')
    if not ((path / 'lead').is_file() or (path / 'ask.md').is_file()):
        raise ValueError(f'not a job folder, it has no lead or ask.md file: {job}')


def backend_for(a):
    """new's backend: (core, why). --core is Core and --pane or --workspace the Herdr TUI; else the setting backend: tui
    (the default), core, or auto when the user sets it, the Herdr TUI inside a Herdr pane (HERDR_WORKSPACE_ID) and Herdr
    Core everywhere else. why says which setting chose Core when no flag asked for it, so the choice is never silent; ''
    otherwise."""
    if a.core or a.pane or a.workspace:
        return a.core, ''
    choice = settings_.load(repo=repo_of(a.cwd), env=os.environ, sets=settings_.SETS).get('backend')
    if choice == 'core':
        return True, 'backend core'
    if choice == 'auto' and not os.environ.get('HERDR_WORKSPACE_ID'):
        return True, 'backend auto: not inside a Herdr pane'
    return False, ''


def rex_for(a):
    """new on Rex: (True, why) for --rex, or for the setting backend rex when no flag names another backend; Rex is
    never picked for anyone (auto keeps the Herdr TUI and Core). --rex with another backend's flag is refused."""
    others = [flag for flag, given in (('--core', a.core), ('--relay', a.relay), ('--pane', a.pane), ('--workspace', a.workspace),
                                       ('--app-space', a.app_space), ('--space', a.space), ('--max-helpers', a.max_helpers)) if given]
    if a.rex and others:
        raise ValueError(f'--rex runs the job on Rex, and {others[0]} is for another backend: drop one of them')
    if a.rex or others:
        return a.rex, '--rex' if a.rex else ''
    choice = settings_.load(repo=repo_of(a.cwd), env=os.environ, sets=settings_.SETS).get('backend')
    return (True, 'backend rex') if choice == 'rex' else (False, '')


def role_defaults(job, agent, kind, model, effort):
    """start's kind, model and effort: the lead keeps its own CLI, model and effort (lead_model); any other agent's come
    from its role, the name up to its first - (role_values)."""
    if agent == job_.roster(job)[1]:
        return kind or job_.lead_kind(job), model, effort
    return role_values(settings_.current(job).values, agent.split('-')[0], kind, model, effort)


def role_values(values, role, kind, model, effort):
    """Each of kind, model and effort by itself: the flag, else roles.<role>, else roles.default. A table's model and
    effort go only with that table's kind (its own, else roles.default.kind), so a Codex start never gets a Claude model:
    with no match the CLI's own default applies (None)."""
    default = values['roles.default.kind']
    kind = kind or values.get(f'roles.{role}.kind') or default

    def pick(field, given):
        for table in (role, 'default'):
            value = values.get(f'roles.{table}.{field}')
            if not given and value and (values.get(f'roles.{table}.kind') or default) == kind:
                return value
        return given
    return kind, pick('model', model), pick('effort', effort)


NATIVE_ONLY = ('next', 'tree', 'snapshot', 'reopen', 'close')


def run(a):
    from . import relay as relay_
    if a.cmd == 'doctor':
        return doctor_.main(a.core, a.tui, a.json, a.rex)
    if a.cmd == 'check':
        return check_.main(a.full, a.json)
    if a.cmd == 'dashboard':
        return dashboard_.main(a.text, a.json, a.job)
    for pair in getattr(a, 'set', None) or []:
        key, _ = settings_.parse_set(pair)
        if a.cmd == 'start' and key in settings_.PROFILE.values():
            raise ValueError(f'{key} applies to the whole job. Set it at stampede new')
    settings_.SETS[:] = getattr(a, 'set', None) or []
    if a.cmd == 'setup':
        return setup_.main(a)
    if a.cmd == 'config' and a.action == 'set':
        path = settings_.set_backend(a.key, a.value)
        out_.emit(None, f'backend = "{a.value}" ({path})', path=str(path))
        return 0
    if a.cmd == 'config':
        found = gates_.overlay(settings_.current(a.job), a.job) if a.job else settings_.load(repo=repo_of())
        print(settings_.show(found, a.json).rstrip('\n'))
        return 1 if found.problems else 0
    if a.cmd == 'prepush':
        return gates_.prepush(a.remote, sys.stdin.read().splitlines(), url=a.url)
    if a.cmd == 'new':
        unknown = [name for name in a.no_gate if name not in gates_.names()]
        if unknown:
            raise ValueError(f'--no-gate {unknown[0]} is no gate: it takes ' + ', '.join(gates_.names()))
        update_.before_new()  # a note when a newer release is out; the job starts all the same
        rex, why = rex_for(a)
        if a.rex_server and not rex:
            raise ValueError('--rex-server names the Rex server of a Rex job: add --rex')
        if rex:
            out_.fact(backend='rex')
            repo = job_.core_repo(a.cwd)
            out_.fact(repo=str(repo))
            server = a.rex_server or os.environ.get('REX_SERVER', '')
            print(f'on Rex ({why}), repo {repo}' + (f', server {server}' if server else ''), flush=True)
            return new(a.file, None, a.name, a.review, None, a.fork, cwd=a.cwd, front=a.front_door, kind=a.lead,
                       lead_model=a.lead_model, lead_effort=a.lead_effort, no_gate=a.no_gate, rex=True, rex_server=server,
                       dashboard=a.dashboard, post_deploy=a.post_deploy_full_suite)
        core, why = backend_for(a)
        out_.fact(backend=('core' if a.relay else 'native') if core else 'tui')  # as <job>/backend names it
        if not (core or a.workspace or a.pane or os.environ.get('HERDR_WORKSPACE_ID')):  # no retry: Core only when asked
            raise ValueError('new runs the job on the Herdr TUI and needs a Herdr pane: run it inside Herdr, or pass --workspace '
                             'or --pane; to run the job on Herdr Core instead, add --core, or for every job: stampede config set backend core'
                             + ('; inside Rex, add --rex' if os.environ.get('REX_BLOCK') else ''))
        if a.cwd and not core:
            raise ValueError('--cwd is for a job on Herdr Core (new --core)')
        if a.relay and not core:
            raise ValueError('--relay is for new --core')
        if core:
            repo = repo_of(a.cwd)  # every Core start names its repo first; flushed, so a refusal on stderr comes after it
            out_.fact(repo=str(repo) if repo else None)
            print(f'on Herdr Core ({why or ("--core --relay" if a.relay else "--core")})' + (f', repo {repo}' if repo else ''), flush=True)
            try:
                return new(a.file, a.workspace, a.name, a.review, a.pane, a.fork, core=True, cwd=a.cwd, front=a.front_door, kind=a.lead,
                           app=a.app_space, relay=a.relay, space=a.space, max_helpers=a.max_helpers, lead_model=a.lead_model,
                           lead_effort=a.lead_effort, no_gate=a.no_gate, dashboard=a.dashboard, post_deploy=a.post_deploy_full_suite)
            except ValueError as error:
                if why and any(text in str(error) for text in ('did not answer', 'not installed', 'needs --cwd')):
                    raise base_.Retry(f'{base_.line(error)}; {why}, so start Herdr Core (hc server start) or pass --cwd <repo>, '
                                      'or run new inside a Herdr pane, or pass --workspace or --pane for the Herdr TUI; to run '
                                      'it on the Herdr TUI, run the next line with your workspace',
                                      ' '.join(['stampede', 'new', '--file', shlex.quote(str(a.file)), '--workspace', '<id>'])) from None
                raise
        return new(a.file, a.workspace or os.environ.get('HERDR_WORKSPACE_ID'), a.name, a.review, a.pane, a.fork, front=a.front_door,
                   kind=a.lead, app=a.app_space, space=a.space, max_helpers=a.max_helpers, lead_model=a.lead_model,
                   lead_effort=a.lead_effort, no_gate=a.no_gate, dashboard=a.dashboard, post_deploy=a.post_deploy_full_suite)
    if a.cmd == 'start' and not a.program:
        if a.targeted_fix:
            a.effort = a.effort or settings_.current(a.job).get('dev.fix_effort')
            if a.effort not in settings_.EFFORTS:
                raise ValueError('unknown --targeted-fix effort: ' + a.effort)
        a.kind, a.model, a.effort = role_defaults(a.job, a.agent, a.kind, a.model, a.effort)
    if a.cmd == 'start':
        out_.fact(kind='program' if a.program else a.kind, model=a.model, effort=a.effort)
    job = getattr(a, 'job', None)
    if a.cmd in NATIVE_ONLY and job_.backend(job) != 'native':
        raise ValueError(f'{a.cmd} is for a native job (new --core); {job} is a {job_.backend(job)} job')
    if a.cmd in ('hook', '_deliver', '_wake') and job_.backend(job) == 'native':
        return 0  # no hooks, no inbox and no deliverer on a native job: Core carries every message
    if a.cmd == '_reopen' and job_.backend(job) == 'rex':
        raise ValueError('reopen is not built for Rex jobs yet: start each agent again with stampede start')
    if a.cmd == '_reopen' and job_.backend(job) == 'native':
        raise ValueError('_reopen is for a relay job; a native job reopens with stampede reopen')
    if a.cmd == 'next':
        return native_.next_(job)
    if a.cmd == 'tree':
        return native_.tree(job, a.json)
    if a.cmd == 'snapshot':
        return native_.snapshot(job)
    if a.cmd == 'reopen':
        return native_.reopen(job, a.fresh, a.prompt, a.rerun_programs)
    if a.cmd == 'close':
        return native_.close(job, a.agent)
    if a.cmd == 'post':
        return owner_.post(a.job, ' '.join(a.text), a.file)
    if a.cmd == 'wait':
        return owner_.wait(a.job, a.timeout)
    if a.cmd == 'start':
        return start(a.job, a.agent, a.kind, a.pane, a.brief, a.model, a.effort, a.report, a.yolo_in, a.cwd, a.tab, a.parent,
                     a.outlive_parent, a.program, a.clean_room, a.targeted_fix)
    if a.cmd == 'tell':
        return owner_.tell(a.job, a.agent, ' '.join(a.text)) or 0
    if a.cmd == 'ask' and a.gate:
        if a.option or not a.sha:
            raise ValueError('a gate takes --sha and no --option: one exact action, yes or no; ask each choice as its own gate')
        return owner_.ask_gate(a.job, ' '.join(a.question), a.sha, a.pr, a.kind)
    if a.cmd == 'ask' and a.kind:
        raise ValueError('--kind is for a gate: ask --gate --kind <name>')
    if a.cmd == 'ask':
        return owner_.ask(a.job, ' '.join(a.question), a.option) and 0
    if a.cmd == 'approve-gate':
        return owner_.approve_gate(a.job, a.gate, a.sha, a.by, a.digest)
    if a.cmd == 'gate-ok':
        return owner_.gate_ok(a.job, a.gate, a.sha)
    if a.cmd == 'cancel':
        return owner_.cancel(a.job, a.ident)
    if a.cmd == 'approve':
        return owner_.approve(a.job, a.by, a.item)
    if a.cmd == 'merge':
        return gates_.merge(a.job, a.pr, a.sha, a.review, a.gate) and 0
    if a.cmd == 'finish':
        return owner_.finish(a.job, ' '.join(a.summary))
    if a.cmd == '_reopen':
        return relay_.reopen(a.job, a.lead, a.prompt, a.fresh)
    if a.cmd == '_reopen-check':
        job = Path(a.job).absolute()
        lead_file = job / 'lead'
        lead = lead_file.read_text().strip() if lead_file.is_file() else ''
        candidates = [(name, kind, model, effort, bool(saved and saved[0]) or name in (lead, a.snapshot_lead))
                      for tab in a.tabs for name, kind, model, effort, *saved in json.loads(tab)]
        refusal = agents_.reopen_refusal(job, candidates, bool(lead or a.snapshot_lead or any(row[-1] for row in candidates)))
        if refusal:
            out_.refuse(refusal)
            return 2
        for name, value in job_.profile_env(job).items():
            print(name + '=' + value)
        return 0
    if a.cmd == '_deliver':
        return tui_.deliver(a.job)
    if a.cmd == '_autoclose':
        return autoclose_.run(a.job)
    if a.cmd == '_mcp-skip':
        hcapi_.target(a.job)
        return native_.settle(a.job, a.address) or 0
    if a.cmd == '_rex-event':
        return rex_.hear(json.loads(sys.stdin.read() or '{}'))
    if a.cmd == '_rex-watch':
        return rex_.watch()
    if a.cmd == '_wake':
        return tui_.wake_lead(a.job) or 0
    if a.cmd == '_ask':
        return owner_.ask_now(a.job, ' '.join(a.question), a.option, a.command, a.gate, a.ident)
    raw = a.payload if a.payload is not None else sys.stdin.read()
    payload = json.loads(raw) if raw.strip() else {}
    lead = a.agent == job_.roster(a.job)[1]
    if a.action == 'watch-paths':
        event = 'CwdChanged' if payload.get('hook_event_name') == 'CwdChanged' else 'SessionStart'
        print(json.dumps({'hookSpecificOutput': {'hookEventName': event, 'watchPaths': hooks_.watch_paths(a.job, a.agent, lead)}}))
        return 0
    if a.action == 'wake':
        lines = hooks_.wake(a.job, a.agent, payload)
        if lines:
            print('\n'.join(lines), file=sys.stderr)
            return 2
        return 0
    out = {'ask-lead': lambda: hooks_.ask_lead(a.job, a.agent, payload), 'claude-stop': lambda: hooks_.claude_stop(a.job, a.agent, payload),
           'codex-notify': lambda: hooks_.codex_notify(a.job, a.agent, payload) or '', 'cursor-stop': lambda: hooks_.cursor_stop(a.job, a.agent, payload),
           'send-file': lambda: hooks_.send_file(a.job, a.agent, payload),
           'session-end': lambda: hooks_.session_end(a.job, a.agent, payload)}[a.action]()
    if out:
        print(out)
    return 0
