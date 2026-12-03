#!/usr/bin/env python3
"""A fake `rex` CLI for the Rex backend's tests: REX=<this file> and FAKE_REX=<a scratch folder>. Never starts a program.

State is FAKE_REX/state.json, every call one JSON line (its argv) in FAKE_REX/calls. As Rex 0.1.0-preview.25 answered
live (2 Dec 2026): a session holds windows (tabs) and blocks (panes); `-s SESSION` scopes a lookup to that session, so a
block elsewhere is exit 3, `Error: block target not found`; with no server and --autostart=false, exit 4. A call picks its
server as rex does, by `-S` or else REX_SERVER: none, or HERE, is this computer's own; any other answers only when listed in
`servers` (else exit 4), and `whoami --json` gives the host id of the one it reached. Every server shares one state. State:
  server      false: this computer's Rex server is not running (exit 4)
  host_id     this computer's host id (default host:here)
  servers     {address: host id}: the other servers that answer
  version     [rex_version, api_revision] (default 0.1.0-preview.25, 24)
  sessions    {sid: {label, active_window, windows: {wid: {label, focused}}}}
  blocks      {bid: {session, window, label, cwd, argv, records, screen, sent, keys, foreground}}
  on_start    {label: records}   the records a new block labelled so starts with (default: one idle record)
  on_send     {bid: change}      applied to the block after its next `send` (records, screen)
  on_enter    {bid: [change]}    each `send-key enter` applies the next change (an empty one: an Enter the CLI dropped;
                                 focused: true puts the owner's focus on the block)
A test shapes them; errors print as Rex's do, on stderr."""
import fcntl, json, os, sys
from pathlib import Path

HOME = Path(os.environ['FAKE_REX'])
HERE = 'unix:///fake/server.sock'


def fail(code, text):
    print('Error: ' + text, file=sys.stderr)
    raise SystemExit(code)


def flags(args, takes=('-s', '-b', '-w', '-c', '--label', '--window', '--split', '--format')):
    """(options, positional, command after --)."""
    opts, pos, i = {}, [], 0
    while i < len(args):
        a = args[i]
        if a == '--':
            return opts, pos, args[i + 1:]
        if '=' in a and a.startswith('--'):
            k, v = a.split('=', 1)
            opts[k] = v
        elif a in takes:
            opts[a] = args[i + 1]
            i += 1
        elif a.startswith('-'):
            opts[a] = True
        else:
            pos.append(a)
        i += 1
    return opts, pos, []


def new_id(state, kind):
    state['next'] = state.get('next', 0) + 1
    return f'{kind}:00000000-0000-7000-8000-{state["next"]:012d}'


def make_block(state, session, window, label, cwd, argv):
    block = new_id(state, 'block')
    state['blocks'][block] = {'session': session, 'window': window, 'label': label or 'shell', 'cwd': cwd, 'argv': argv,
                              'records': state.get('on_start', {}).get(label, [{'state': 'idle', 'app': 'fake'}]) if argv else [],
                              'screen': '', 'sent': [], 'keys': []}
    return block


def block_in(state, opts):
    """The block -b names, inside the session -s names: exit 3 when it is not there."""
    block = state['blocks'].get(opts.get('-b'))
    if not block or ('-s' in opts and block['session'] != opts['-s'] and opts['-s'] != opts.get('-b')):
        fail(3, 'block target not found')
    return opts['-b'], block


def command(state, argv):
    if argv[:1] != ['--autostart=false']:
        fail(2, 'stampede must pass --autostart=false first')
    argv = argv[1:]
    server = os.environ.get('REX_SERVER', '')
    if argv[:1] == ['-S']:
        server, argv = argv[1], argv[2:]
    if argv[:2] == ['version', '--json']:
        version, api = state.get('version', ['0.1.0-preview.25', 24])
        return print(json.dumps({'rex_version': version, 'api_revision': api}))
    if server in ('', HERE):
        if not state.get('server', True):
            fail(4, f'no Rex server is running at {HERE} and autostart is disabled')
        host = state.get('host_id', 'host:here')
    elif server in state.get('servers', {}):
        host = state['servers'][server]
    else:
        fail(4, f'connecting to Rex server {server}: nothing answered')
    verb, args = argv[0], argv[1:]
    opts, pos, cmd = flags(args)
    if verb == 'ls':
        return print('LABEL  ID')
    if argv[:2] == ['whoami', '--json']:
        return print(json.dumps({'endpoint': server or HERE, 'host_id': host}))
    if verb == 'new':
        session, window = new_id(state, 'session'), new_id(state, 'window')
        state['sessions'][session] = {'label': pos[0], 'active_window': window,
                                      'windows': {window: {'label': opts.get('--window', ''), 'focused': None}}}
        block = make_block(state, session, window, '', opts.get('-c'), cmd)
        state['sessions'][session]['windows'][window]['focused'] = block
        return print(json.dumps({'session_id': session, 'initial_windows': [{'window_id': window, 'block_ids': [block]}]}))
    if verb in ('run', 'split'):
        session = state['sessions'].get(opts.get('-s'))
        if not session:
            fail(3, 'session target not found')
        if verb == 'run':
            window = new_id(state, 'window')
            session['windows'][window] = {'label': '', 'focused': None}
        else:
            window = block_in(state, opts)[1]['window']
        block = make_block(state, opts['-s'], window, opts.get('--label'), opts.get('-c'), cmd)
        if not session['windows'][window]['focused']:
            session['windows'][window]['focused'] = block
        if opts.get('--focus') != 'false':
            session['active_window'], session['windows'][window]['focused'] = window, block
        return print(json.dumps({'window_id': window, 'block_ids': [block]} if verb == 'run' else
                                {'anchor_id': opts['-b'], 'block_ids': [block]}))
    if argv[:2] == ['block', 'rename']:
        _, block = block_in(state, {**opts, '-b': pos[1]})
        block['label'] = pos[2]
        return
    if argv[:2] == ['window', 'rename']:
        state['sessions'][opts['-s']]['windows'][pos[1]]['label'] = pos[2]
        return
    if argv[:2] == ['session', 'inspect']:
        session = state['sessions'].get(pos[1] if len(pos) > 1 else '')
        if not session:
            fail(3, 'session target not found')
        return print(json.dumps({'session_id': pos[1], 'label': session['label'], 'active_window_id': session['active_window'],
                                 'windows': [{'window_id': w, 'label': v['label'], 'focused_block_id': v['focused']}
                                             for w, v in session['windows'].items()]}))
    if verb == 'do':
        _, block = block_in(state, opts)
        if pos[0] == 'com.superlogical.terminal.program_status':
            return print(json.dumps({'records': block['records']}))
        if pos[0] == 'com.superlogical.terminal.process':
            return print(json.dumps({'foreground': block.get('foreground', {'name': 'zsh', 'cwd': block['cwd']})}))
        fail(2, 'unknown action ' + pos[0])
    if verb == 'capture':
        return print(block_in(state, opts)[1]['screen'])
    if verb == 'send':
        bid, block = block_in(state, opts)
        block['sent'].append((pos or cmd)[0])
        block.update(state.get('on_send', {}).pop(bid, {}))
        return
    if verb == 'send-key':
        bid, block = block_in(state, opts)
        block['keys'] += pos
        changes = state.get('on_enter', {}).get(bid)
        if 'enter' in pos and changes:
            change = changes.pop(0)
            if change.pop('focused', False):
                session = state['sessions'][block['session']]
                session['active_window'] = block['window']
                session['windows'][block['window']]['focused'] = bid
            block.update(change)
        return
    if verb == 'kill':
        for session in pos:
            state['sessions'].pop(session, None)
            state['blocks'] = {b: v for b, v in state['blocks'].items() if v['session'] != session}
        return
    fail(2, 'the fake rex has no ' + verb)


def main(argv):
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (HOME / 'calls').open('a') as log:
            log.write(json.dumps(argv) + '\n')
        path = HOME / 'state.json'
        state = json.loads(path.read_text()) if path.is_file() else {}
        state.setdefault('sessions', {})
        state.setdefault('blocks', {})
        try:
            command(state, argv)
        finally:
            path.write_text(json.dumps(state))


if __name__ == '__main__':
    main(sys.argv[1:])
