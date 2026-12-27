"""stampede's settings: each key resolved from layers, lowest first, the last one that sets it wins.
1 defaults.toml beside this file (the list of keys), 2 the user's config.toml, 3 <repo>/.stampede.toml, 4 the
environment (the variable names stampede always read), 5 a command's flags, then its --set key=value pairs.
A bad value, an unknown key or a file that does not parse is skipped and named in problems; it never stops a command."""
import copy, difflib, json, os, re, socket, sys, tempfile
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.9 and 3.10
    tomllib = None

DEFAULTS_FILE = Path(__file__).resolve().parent / 'defaults.toml'
PROFILE = {'CODEX_HOME': 'profile.codex', 'CLAUDE_CONFIG_DIR': 'profile.claude'}
ENV = {**PROFILE, 'FLEET_LEAD_KIND': 'lead.kind', 'FLEET_LEAD_FORBID': 'lead.forbid', 'FLEET_LEAD_ALLOW': 'lead.allow',
       'FLEET_ASK_CMD': 'ask.command', 'FLEET_JOBS_ROOT': 'jobs_root',
       'FLEET_TRUST_ROOT': 'trust_root', 'STAMPEDE_MAX_HELPERS': 'helpers.max', 'STAMPEDE_TAB_PANES': 'helpers.tab_panes'}
# FLEET_LEAD_MODEL and FLEET_LEAD_EFFORT set the pair of the CLI the model belongs to: see lead_env.
USER_ONLY = ('profile.', 'ask.command', 'jobs_root', 'trust_root', 'gates.', 'lead.forbid', 'lead.allow',
             'workers.forbid', 'workers.max_effort', 'backend', 'finish.', 'dashboard.', 'claude.')
ENV_ONLY = (  # read by other programs too, so they stay environment variables: (name, default, what it does)
    ('FLEET_WATCH_INTERVAL', '30', 'seconds between passes of fleet-watch.sh'),
    ('FLEET_WATCH_PASSES', '0', 'fleet-watch.sh stops after this many passes; 0 runs until stopped'),
    ('FLEET_WATCH_NOTIFY', '1', '0 turns off the phone push for stalls and vanished agents'),
    ('HERDR_EVENTS_MACHINE', socket.gethostname().split('.')[0], 'short hostname sent with every event'),
    ('HERDR_EVENTS_HOME', '~/.herdr-events', 'the event queue and dead letters'),
    ('HERDR_EVENTS_ROUTES_DIR', '~/.config/herdr-events/routes', 'one file per route, holding URL= and KEY='),  # $HERDR_EVENTS_DIR/routes
    ('HERDR_EVENTS_FLUSH_LOG', '~/.herdr-events/flush.log', "the flusher's log"),  # $HERDR_EVENTS_HOME/flush.log
    ('HERDR_EVENTS_DIR', '~/.config/herdr-events', 'owner tags, job markers, handed panes'),
    ('HERDR_EVENTS_FALLBACK_ROUTE', '', 'a route for an owner with no route file, and for a Codex turn outside Herdr'),
    ('HERDR_EVENTS_LAUNCHD', 'local', 'the label prefix of the two macOS launchd jobs herdr-doctor checks'),
    ('HERDR_DOCTOR_EXTRA', '', 'an executable of your own that herdr-doctor runs last'),
    ('HERDR_EVENTS_STALE_MINUTES', '30', "minutes a working terminal's screen may stay unchanged before stale"),
    ('HC', 'hc', 'the Herdr Core binary'),
    ('HC_SESSION', 'default', 'which core'),
    ('HC_SOCKET', '', "that core's socket; empty is Core's default path for the session"),
    ('STAMPEDE_APP_SPACE', '0', '1: every new --core --relay job labels its agents for the Herdr app'),
    ('STAMPEDE_NO_UPDATE_CHECK', '0', "1 turns every check for a newer release off: the daily notice, and the note new prints"),
    ('STAMPEDE_UPDATE_URL', 'https://api.github.com/repos/vib-z/stampede/releases/latest', 'where it reads the latest release and its notes, at most once a day'))
KEY = re.compile(r'[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*')
ROLE = re.compile(r'roles\.[a-z0-9_]+\.(kind|model|effort)')  # a role of the user's own is a setting too: strings only
# A lead of any kind has its model and effort (strings, empty for the CLI's own default) and its own flags (a list).
AGENT = re.compile(r'[a-z][a-z0-9_-]{0,31}')  # an agent's name, as base.NAME (settings imports nothing of the package)
LEAD_KEY = re.compile(r'lead\.[a-z][a-z0-9_-]{0,31}\.(model|effort|args)')


def user_only(key):
    """A key taken only from the user's own file, the environment, a flag or --set: never from a repo's file or a job's
    settings.json. lead.<kind>.args is one: it is the lead's own command line, where a never-ask flag would go."""
    return key.startswith(USER_ONLY) or bool(LEAD_KEY.fullmatch(key)) and key.endswith('.args')
LEAD_DEFAULT = {'model': '', 'effort': '', 'args': []}
EFFORTS = ('none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max', 'ultra')
CHOICES = {'backend': ('auto', 'tui', 'core', 'rex'), 'helpers.layout': ('grid', 'columns', 'rows'), 'review.step': ('end', 'each', 'none'),
           'merge.method': ('squash', 'merge', 'rebase'),
           'dev.fix_effort': EFFORTS, 'workers.max_effort': (*EFFORTS, ''), 'dashboard.app': ('faceplate', 'text'),
           'roles.kind': ('claude', 'codex', 'cursor', 'hermes', 'kimi')}  # roles.kind: every roles.<role>.kind


def choices(key):
    """The values a key takes, or None for a key that takes any value of its type."""
    return CHOICES['roles.kind'] if ROLE.fullmatch(key) and key.endswith('.kind') else CHOICES.get(key)


CONTROL = re.compile(r'[\x00-\x08\x0a-\x1f\x7f]')  # TOML refuses these raw in a string or comment; a tab is fine
ESCAPES = {'b': '\b', 't': '\t', 'n': '\n', 'f': '\f', 'r': '\r', '"': '"', '\\': '\\'}
NUMBER = re.compile(r'[+-]?(0|[1-9](?:_?[0-9])*)(\.[0-9](?:_?[0-9])*)?([eE][+-]?[0-9](?:_?[0-9])*)?')  # ASCII digits only


def loads_subset(text):
    """The TOML these files use, for a Python without tomllib: comments, [table] and [a.b] headers, key = value (dotted keys
    too) with strings, integers, floats, booleans and arrays of those. Raises ValueError on anything else, and on what
    TOML itself refuses (a table declared twice, a bad number, escape or control character), as tomllib does."""
    out, i, n = {}, 0, len(text)
    table, declared, dotted = out, set(), set()

    def fail(why):
        raise ValueError(f'line {text.count(chr(10), 0, i) + 1}: {why}')

    def skip(newlines):
        nonlocal i
        while i < n:
            if text[i] in ' \t' or text.startswith('\r\n', i) or (newlines and text[i] == '\n'):  # a lone \r ends nothing
                i += 1
            elif text[i] == '#':
                j = text.find('\n', i)
                j = n if j < 0 else j
                if CONTROL.search(text[i:j].rstrip('\r')):
                    fail('a control character in a comment')
                i = j
            else:
                break

    def end_of_line():
        skip(False)
        if i < n and text[i] != '\n':
            fail('expected the end of the line')

    def name(stop):
        nonlocal i
        j = text.find(stop, i)
        key = text[i:j].strip(' \t') if j >= 0 else ''  # TOML's whitespace is a space or a tab, nothing else
        if not KEY.fullmatch(key):
            fail(f'bad key {key!r}')
        i = j + 1
        return tuple(part.strip(' \t') for part in key.split('.'))

    def into(node, parts):
        for part in parts:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                fail(f'{part} is already a value')
        return node

    def basic():
        nonlocal i
        i, chars = i + 1, []
        while True:
            c = text[i] if i < n else '\n'
            if c == '"':
                i += 1
                return ''.join(chars)
            if c == '\n' or CONTROL.match(c):
                fail('an unclosed string, or a control character in one')
            if c != '\\':
                chars.append(c)
                i += 1
                continue
            code = text[i + 1:i + 2]
            if code in ESCAPES:
                chars.append(ESCAPES[code])
                i += 2
            elif code in ('u', 'U'):
                digits = text[i + 2:i + (6 if code == 'u' else 10)]
                if not re.fullmatch(r'[0-9A-Fa-f]{4}' if code == 'u' else r'[0-9A-Fa-f]{8}', digits) or \
                        0xD800 <= int(digits, 16) <= 0xDFFF or int(digits, 16) > 0x10FFFF:
                    fail('an escape that is not a Unicode scalar value')
                chars.append(chr(int(digits, 16)))
                i += 2 + len(digits)
            else:
                fail(f'an unknown escape \\{code}')

    def value():
        nonlocal i
        c = text[i] if i < n else ''
        if c == '"':
            return basic()
        if c == "'":
            j = text.find("'", i + 1)
            if j < 0 or CONTROL.search(text[i + 1:j]):
                fail('an unclosed string, or a control character in one')
            word, i = text[i + 1:j], j + 1
            return word
        if c == '[':
            i, items = i + 1, []
            while True:
                skip(True)
                if i < n and text[i] == ']':
                    i += 1
                    return items
                items.append(value())
                skip(True)
                if i < n and text[i] == ',':
                    i += 1
                elif not (i < n and text[i] == ']'):
                    fail('expected , or ] in an array')
        for word in ('true', 'false'):
            if text.startswith(word, i):
                i += len(word)
                return word == 'true'
        m = NUMBER.match(text, i)
        if not m:
            fail('expected a value')
        i = m.end()
        word = m.group(0).replace('_', '')
        return float(word) if m.group(2) or m.group(3) else int(word)

    path = ()
    while True:
        skip(True)
        if i >= n:
            return out
        if text[i] == '[':
            i += 1
            path = name(']')
            if path in declared or path in dotted:
                fail(f'[{".".join(path)}] is declared twice')
            declared.add(path)
            table = into(out, path)
        else:
            parts = name('=')
            skip(False)
            node = into(table, parts[:-1])
            dotted.update(path + parts[:k] for k in range(1, len(parts)))
            if parts[-1] in node:
                fail(f'{parts[-1]} is set twice')
            node[parts[-1]] = value()
        end_of_line()


def parse(text):
    return tomllib.loads(text) if tomllib else loads_subset(text)


def flatten(tree, prefix=''):
    out = {}
    for key, value in tree.items():
        out.update(flatten(value, prefix + key + '.') if isinstance(value, dict) else {prefix + key: value})
    return out


DEFAULTS = flatten(parse(DEFAULTS_FILE.read_text(encoding='utf-8')))


def kind(value):
    return f'a list of {kind(value[0])}' if isinstance(value, list) and value else type(value).__name__


def fits(value, default):
    """The default's type is the key's type; a list's items take the type of the default's first item."""
    if isinstance(default, list):
        return isinstance(value, list) and all(type(item) is type(default[0] if default else '') for item in value)
    return type(value) is type(default)


def lead_env(env):
    """FLEET_LEAD_MODEL and FLEET_LEAD_EFFORT, as a pair, for the CLI the model belongs to: a gpt-... model is Codex's, any
    other (or none) Claude's. So a Claude lead's settings never reach a Codex one, nor the other way round."""
    model = env.get('FLEET_LEAD_MODEL') or ''
    cli = 'codex' if model.startswith('gpt') else 'claude'
    pairs = ((f'lead.{cli}.model', 'FLEET_LEAD_MODEL'), (f'lead.{cli}.effort', 'FLEET_LEAD_EFFORT'))
    return [(key, name) for key, name in pairs if env.get(name)]


class Settings:
    def __init__(self, values, sources, problems, files, environment, exported=()):
        self.values, self.sources, self.problems, self.files, self.environment = values, sources, problems, files, environment
        self.exported = set(exported)  # the environment-only names set in the environment (even to their default)

    def get(self, key):
        """A key's value; lead.<kind>.model, .effort or .args of a kind with no default is empty."""
        if key not in self.values and LEAD_KEY.fullmatch(key):
            return copy.copy(LEAD_DEFAULT[key.rpartition('.')[2]])
        return self.values[key]

    def profile_env(self):
        return {name: self.get(key) for name, key in PROFILE.items() if self.get(key)}

    def source(self, key):
        return self.sources.get(key, 'default') if LEAD_KEY.fullmatch(key) else self.sources[key]


def parse_set(pair):
    """--set key=value: the value read as a TOML value, else as the plain string it is."""
    key, eq, text = pair.partition('=')
    key, text = key.strip(), text.strip()
    if not eq or not KEY.fullmatch(key) or not text:
        raise ValueError(f'--set takes key=value, such as helpers.max=6; not {pair!r}')
    try:
        return key, parse('v = ' + text)['v']
    except ValueError:
        return key, text


def user_file(env=None, home=None):
    env = os.environ if env is None else env
    return Path(env.get('XDG_CONFIG_HOME') or Path(home or Path.home()) / '.config') / 'stampede' / 'config.toml'


def set_backend(key, value):
    """config set: writes backend, the one key it takes, to the user's own file (edit_user, then write_user)."""
    path = user_file()
    if key != 'backend':
        raise ValueError(f'config set takes backend only; for {key}, edit {path}')
    if value not in CHOICES['backend']:
        raise ValueError(f'backend must be one of {", ".join(CHOICES["backend"])}, not {value!r}')
    write_user(*edit_user({'backend': value}))
    return path


def encode(value):
    """A setting's value as TOML: a string (JSON's escapes are TOML's), a boolean, an integer, or a list of those."""
    if isinstance(value, list):
        return '[' + ', '.join(encode(item) for item in value) + ']'
    return json.dumps(value, ensure_ascii=False)


def edit_user(changes):
    """(path, old, new): the user's own file (through a link, the file it names) as bytes, and as it would be with each
    key of changes set. Nothing is written here. Each key is exactly that change or a refusal: every other byte is kept;
    a key already in the file must be one plain line `name = <value>` in its table, whose value is replaced (a comment at
    its end stays); a new key goes
    first in its table, a new table at the end, and a top-level key before every table; then the new text is parsed
    back whole and must equal the old with that one value. A key that already has the value changes nothing."""
    path = user_file()
    target = path.resolve()
    old = target.read_bytes() if target.is_file() else b''

    def parsed(text):
        try:
            return parse(text.decode() if isinstance(text, bytes) else text)
        except ValueError as error:  # TOML and UTF-8 errors are ValueErrors
            raise ValueError(f'{path} does not parse ({str(error).splitlines()[0] if str(error) else type(error).__name__}): fix it by hand; nothing was changed') from None

    def by_hand(why):
        return ValueError(f'{path}: {why}: edit the file by hand; nothing was changed')
    tree, text = parsed(old), old.decode()
    eol = '\r\n' if '\r\n' in text else '\n'
    for key, value in changes.items():
        *table, name = key.split('.')
        node = tree
        for part in table:
            node = node.get(part, {}) if isinstance(node, dict) else None
        if not isinstance(node, dict):
            raise by_hand(f'{".".join(table)} is a value there, so {key} cannot be set')
        if name in node and node[name] == value and type(node[name]) is type(value):
            continue
        wanted = f'{name} = {encode(value)}'
        header = re.compile(r'(?m)^[ \t]*\[' + re.escape('.'.join(table)) + r'\][ \t]*(?:#[^\r\n]*)?\r?$\n?')
        found = header.findall(text) if table else ['']
        if len(found) > 1:
            raise by_hand(f'[{".".join(table)}] stands there more than once')
        begin = header.search(text).end() if table and found else 0
        rest = re.search(r'(?m)^[ \t]*\[', text[begin:])
        stop = begin + rest.start() if rest else len(text)
        line = re.compile(r'(?m)^([ \t]*)' + re.escape(name) + r'[ \t]*=[ \t]*(?:"[^"\\\r\n]*"|true|false|[+-]?[0-9]+)([ \t]*#[^\r\n]*)?[ \t]*(?=\r?$)')
        if name in node:  # the one plain line of its table, or nothing: a second definition would not parse
            if not found or len(line.findall(text[begin:stop])) != 1:
                raise by_hand(f'its {key} is not one plain line {name} = <value>')
            new = text[:begin] + line.sub(lambda m: m.group(1) + wanted + (m.group(2) or ''), text[begin:stop], count=1) + text[stop:]
        elif found:  # first in its table (a top-level key: first in the file, before any table)
            new = text[:begin] + (eol if begin and text[begin - 1] != '\n' else '') + wanted + eol + text[begin:]
        else:
            new = text + (eol if text and not text.endswith('\n') else '') + (eol if text else '') + f'[{".".join(table)}]{eol}{wanted}{eol}'
        expected = copy.deepcopy(tree)
        node = expected
        for part in table:
            node = node.setdefault(part, {})
        node[name] = value
        try:  # the whole file: only this key may differ, and it must be the value asked for
            same = parse(new) == expected
        except ValueError:
            same = False
        if not same:
            raise by_hand(f'the change would not set only {key} to {encode(value)}')
        tree, text = expected, new
    return path, old, text.encode()


def write_user(path, old, new):
    """Put new in place of the user's file, which must still hold old (it was read to make new): a unique temporary file
    with the old mode, renamed over it, so the file is whole at every moment. Bytes that do not differ write nothing."""
    target = path.resolve()
    if new == old:
        return
    if (target.read_bytes() if target.is_file() else b'') != old:
        raise ValueError(f'{path} changed while this ran: run it again; nothing was changed')
    target.parent.mkdir(parents=True, exist_ok=True)
    umask = os.umask(0)
    os.umask(umask)
    mode = target.stat().st_mode & 0o7777 if target.is_file() else 0o666 & ~umask
    fd, temp = tempfile.mkstemp(dir=target.parent, prefix='.' + target.name + '.')
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(new)
        os.chmod(temp, mode)
        os.replace(temp, target)
    except BaseException:
        os.unlink(temp)
        raise


def account_path(path):
    return isinstance(path, str) and os.path.isabs(path) and not CONTROL.search(path)


def load(repo=None, env=None, flags=None, sets=(), home=None, saved=None):
    """Every setting with the layer it came from. saved: a job's settings.json, whose values beat the files and the
    environment; a key it holds as a default follows them, as before the job had the file. A user-only key never comes
    from it: the job's agents can write the job folder, so its source labels grant nothing."""
    env = os.environ if env is None else env
    user = user_file(env, home)
    paths = {'user': user} if repo is None else {'user': user, 'repo': Path(repo) / '.stampede.toml'}
    values, sources, problems = dict(DEFAULTS), dict.fromkeys(DEFAULTS, 'default'), []

    def put(key, value, source, where):
        if source == 'repo' and user_only(key):
            problems.append(f'{where}: {key} is taken only from your own {user}, the environment or a flag, '
                            f'never from a repo; skipped')
        elif ROLE.fullmatch(key) and key not in DEFAULTS and not (isinstance(value, str) and value):
            problems.append(f'{where}: {key} must be a str, not {value!r}; skipped')
        elif LEAD_KEY.fullmatch(key) and not fits(value, LEAD_DEFAULT[key.rpartition('.')[2]]):
            problems.append(f'{where}: {key} must be {"a list of str" if key.endswith(".args") else "a str"}, not {value!r}; skipped')
        elif key == 'lead.kind' and not (isinstance(value, str) and AGENT.fullmatch(value)):
            problems.append(f'{where}: lead.kind must be an agent\'s name in lowercase, such as claude, codex or hermes, not {value!r}; skipped')
        elif key not in DEFAULTS and not ROLE.fullmatch(key) and not LEAD_KEY.fullmatch(key):
            close = difflib.get_close_matches(key, DEFAULTS, n=1)
            problems.append(f'{where}: {key} is not a setting' + (f' (did you mean {close[0]}?)' if close else '') + '; skipped')
        elif key in DEFAULTS and not fits(value, DEFAULTS[key]) and not LEAD_KEY.fullmatch(key):
            problems.append(f'{where}: {key} must be {kind(DEFAULTS[key])}, not {value!r}; skipped')
        elif key in PROFILE.values() and value:
            path = os.path.expanduser(value)
            if not account_path(path):
                problems.append(f'{where}: {key} needs an absolute path or ~/folder without control characters')
            else:
                values[key], sources[key] = path, source
        elif value not in (choices(key) or (value,)):
            allowed = ', '.join(option or '""' for option in choices(key))
            problems.append(f'{where}: {key} must be one of {allowed}, not {value!r}; skipped')
        else:
            values[key], sources[key] = value, source

    for source, path in paths.items():
        if path.exists():
            try:
                tree = flatten(parse(path.read_text(encoding='utf-8')))
            except (OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
                problems.append(f'{path}: not readable TOML ({error}); the whole file is skipped')
                continue
            for key, value in tree.items():
                put(key, value, source, path)
    for key, name in [(key, name) for name, key in ENV.items() if env.get(name)] + lead_env(env):
        text = env[name]
        number = isinstance(DEFAULTS[key], int) and re.fullmatch(r'[+-]?[0-9]+', text)
        if isinstance(DEFAULTS[key], list):  # a list from the environment: comma-separated
            text = [item.strip() for item in text.split(',') if item.strip()]
        put(key, int(text) if number else text, 'env:' + name, 'environment ' + name)
    for key, value in (saved or {}).get('values', {}).items():
        source = saved['sources'].get(key, 'default')
        if isinstance(source, str) and source != 'default' and not user_only(key):
            put(key, value, source, 'the job\'s settings.json')
    for key, value in (flags or {}).items():
        if value is not None:  # a flag the command was not given
            put(key, value, 'flag', 'flag ' + key)
    for pair in sets:
        put(*parse_set(pair), 'set', '--set ' + pair)
    files = {source: {'path': str(path), 'exists': path.exists()} for source, path in paths.items()}
    environment = {name: env.get(name) or default for name, default, _ in ENV_ONLY}  # an empty one means unset
    for name, under, leaf in (('HERDR_EVENTS_ROUTES_DIR', 'HERDR_EVENTS_DIR', 'routes'),
                              ('HERDR_EVENTS_FLUSH_LOG', 'HERDR_EVENTS_HOME', 'flush.log')):
        if not env.get(name):  # as the helper scripts make it
            environment[name] = environment[under].rstrip('/') + '/' + leaf
    return Settings(values, sources, problems, files, environment, [name for name, _, _ in ENV_ONLY if env.get(name)])


SETS = []  # this command's --set pairs (cli puts them here): every setting it reads applies them
VERSION_FILE = Path(__file__).resolve().parents[4] / 'VERSION'


def current(job=None):
    """The settings this process works with: a job's settings.json when it has one, else the user file and the
    environment as they are now; then this command's --set pairs. Read afresh each time: the files are small, and a
    copy kept by modification time goes stale when a file is written twice within the clock's grain."""
    path = Path(job) / 'settings.json' if job else None
    saved, bad = None, ''
    try:
        saved = json.loads(path.read_text()) if path and path.exists() else None
    except (OSError, ValueError, RecursionError) as error:
        bad = str(error)
    if saved is not None and not (isinstance(saved, dict) and isinstance(saved.get('values'), dict)
                                  and isinstance(saved.get('sources'), dict)):
        saved, bad = None, 'not {"values": {...}, "sources": {...}}'
    settings = load(env=os.environ, sets=SETS, saved=saved)
    if saved or bad:
        settings.files['job'] = {'path': str(path), 'exists': True}
    if bad:  # the live layers, as for a job made before settings.json
        settings.problems.append(f'{path}: not a stampede settings file ({bad}); the live layers apply')
    return settings


def for_new(repo, flags):
    """stampede new's settings: every layer, with the job's repo, then new's own flags and --set pairs. While the
    config has problems no job starts: each is printed, then a ValueError says what to do."""
    settings = load(repo=repo, env=os.environ, flags=flags, sets=SETS)
    if settings.problems:
        print('\n'.join(settings.problems), file=sys.stderr)
        raise ValueError('fix it or remove the key: stampede config show')
    return settings


def save(job, settings):
    """<job>/settings.json: what the job resolved at new, so every later command for it keeps those choices."""
    version = VERSION_FILE.read_text().strip() if VERSION_FILE.is_file() else ''
    mine = [key for key in settings.values if not user_only(key)]  # user-only keys stay the user's, live
    (Path(job) / 'settings.json').write_text(json.dumps({'values': {k: settings.values[k] for k in mine},
                                                         'sources': {k: settings.sources[k] for k in mine},
                                                         'version': version}, indent=2) + '\n')


def show(settings, as_json=False):
    """What every setting is and where it came from, then the environment-only variables, then the problems."""
    if as_json:
        return json.dumps({'values': settings.values, 'sources': settings.sources, 'files': settings.files,
                           'environment': settings.environment, 'problems': settings.problems}, indent=2)
    lines = [f"# {source} config: {f['path']} ({'found' if f['exists'] else 'none'})" for source, f in settings.files.items()]
    table = None
    for key, value in settings.values.items():
        if key.rpartition('.')[0] != table:
            table = key.rpartition('.')[0]
            lines.append('')
        lines.append(f'{key} = {json.dumps(value)}  ({settings.source(key)})')
    lines += ['', '# environment only: other programs read these too']
    lines += [f'{name} = {json.dumps(value)}  ({"env" if name in settings.exported else "default"})'
              for name, value in settings.environment.items()]
    if settings.problems:
        lines += ['', '# problems'] + settings.problems
    return '\n'.join(lines) + '\n'
