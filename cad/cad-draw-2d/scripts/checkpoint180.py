"""Local drawing checkpoints; this module never addresses an active CAD document.

Only the revision named by HEAD and its previous chain have committed. An orphaned
prepared revision or staging tree after interruption is never replayed on startup.
Callbacks are trusted local Python functions, not commands accepted over MCP.
"""
from contextlib import contextmanager, suppress
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import stat
import time
import uuid

_ID = re.compile('[0-9a-f]{64}')
_FILES = {'dwg': 'sheet.dwg', 'pdf': 'sheet.pdf', 'readback': 'readback.dxf',
          'measured': 'measured.json'}


def _need(test, why):
    if not test:
        raise ValueError(why)


def _safe(p, folder=False, optional=False):
    try:
        s = p.lstat()
    except FileNotFoundError:
        if optional:
            return False
        raise ValueError('MISSING ' + p.name) from None
    _need(not stat.S_ISLNK(s.st_mode) and not (
        getattr(s, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT), 'LINK ' + p.name)
    if folder:
        _need(stat.S_ISDIR(s.st_mode), 'EXPECTED_DIR ' + p.name)
    else:
        _need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'UNSAFE_FILE ' + p.name)
    return True


def _directory(p, create=False):
    raw = Path(p)
    _need('..' not in raw.parts, 'PARENT_PATH')
    p = raw.absolute()
    for base in reversed(p.parents):
        _safe(base, True)
    if create:
        p.mkdir(exist_ok=True)
    _safe(p, True)
    return p


def _history(root, create=False):
    base = _directory(root, create)
    path = _directory(base / '.history180', create)
    for n in ('refs', 'data', 'work', 'events'):
        if create:
            (path / n).mkdir(exist_ok=True)
        _safe(path / n, True)
    return path


@contextmanager
def _writer(path):
    """Kernel byte-range lock on Windows; process exit releases it automatically."""
    lock = path / 'writer.lock'
    _safe(lock, optional=True)
    flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(lock, flags, 0o600)
    try:
        _safe(lock)
        _need(os.path.samestat(os.fstat(fd), lock.stat()), 'LOCK_CHANGED')
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError('BUSY') from None
        yield
    finally:
        with suppress(OSError):
            os.close(fd)


def _bytes(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf8')


def _new(path, contents):
    _directory(path.parent)
    with path.open('xb') as f:
        f.write(contents)
        f.flush()
        os.fsync(f.fileno())


def _sha(p, dest=None):
    """Read one standalone file and optionally copy exactly the bytes being hashed."""
    _safe(p)
    h = hashlib.sha256()
    with p.open('rb') as f:
        _need(os.path.samestat(p.lstat(), os.fstat(f.fileno())), 'SOURCE_CHANGED')
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
            if dest is not None:
                dest.write(chunk)
    return h.hexdigest()


def _scan(path, skip=None):
    _directory(path)
    tree = {}

    def visit(base):
        for p in sorted(base.iterdir()):
            if skip is not None and p == skip:
                continue
            key = p.relative_to(path).as_posix()
            _need(':' not in p.name and '\\' not in p.name, 'UNSAFE_NAME')
            folder = stat.S_ISDIR(p.lstat().st_mode)
            _safe(p, folder)
            if folder:
                tree[key] = None
                visit(p)
            else:
                tree[key] = _sha(p)
    visit(path)
    for filename in _FILES.values():
        _need(tree.get(filename) and (path / filename).stat().st_size > 0,
              'MISSING_ARTIFACT ' + filename)
    return tree


def _copy(src, dest, files):
    _directory(dest.parent)
    dest.mkdir()
    for key, digest in sorted(files.items()):
        a, b = src / key, dest / key
        if digest is None:
            b.mkdir()
        else:
            with b.open('xb') as f:
                _need(_sha(a, f) == digest, 'SOURCE_CHANGED ' + key)
                f.flush()
                os.fsync(f.fileno())
    _need(_scan(dest) == files, 'COPY_INTEGRITY')


def _head(path):
    p = path / 'HEAD'
    if not _safe(p, optional=True):
        return None
    data = p.read_text('ascii')
    _need(_ID.fullmatch(data), 'BAD_HEAD')
    return data


def _read(path, revision):
    _need(type(revision) is str and _ID.fullmatch(revision), 'UNKNOWN_REVISION')
    ref = path / 'refs' / (revision + '.json')
    _safe(ref)
    data = ref.read_bytes()
    _need(hashlib.sha256(data).hexdigest() == revision, 'REFERENCE_INTEGRITY')
    result = json.loads(data)
    _need(result['approved'] is False and re.fullmatch('[0-9a-f]{32}', result['snapshot']),
          'INVALID_REFERENCE')
    _need(_scan(path / 'data' / result['snapshot']) == result['files'], 'SNAPSHOT_CHANGED')
    return result


def _answer(rev, record, state, **more):
    r = record or {}
    return dict(status=state, revision=rev, snapshot=r.get('snapshot'), rollback=r.get('parent'),
                can_rollback=bool(r.get('parent')), approved=False,
                previous=r.get('previous'), evidence=r.get('evidence'), **more)


def current(root):
    """Return a validated, immutable-by-convention path. Callers must never edit it."""
    path = _history(root)
    record = _read(path, _head(path))
    return path / 'data' / record['snapshot']


def status(root):
    try:
        path = _history(root)
        rev = _head(path)
        return _answer(rev, _read(path, rev), 'READY')
    except Exception as e:
        return _answer(None, None, 'HOLD', reason=_message(e))


def _message(e):
    return (' '.join(str(e).split())[:300] if isinstance(e, (ValueError, RuntimeError))
            else type(e).__name__)


def _consistent(result):
    return (type(result) is dict and result.get('success', True) is True
            and result.get('ok', True) is True and not result.get('errors')
            and not result.get('error'))


def _proof(result, files):
    _need(_consistent(result) and result.get('status') == 'REVIEW'
          and result.get('approved') is False, 'VERIFICATION_FAILED')
    e = result.get('evidence')
    _need(type(e) is dict and type(e.get('checks')) is int and e['checks'] > 0,
          'NO_CHECK_EVIDENCE')
    for key, filename in _FILES.items():
        if key != 'measured' or key in e:
            _need(e.get(key) == files[filename], 'STALE_EVIDENCE ' + key)
    return dict(checks=e['checks'], **{k: files[v] for k, v in _FILES.items()})


def _publish(path, expected, revision):
    """Only switching this small same-directory pointer commits a prepared version."""
    tmp = path / ('next-' + revision)
    _new(tmp, revision.encode('ascii'))
    for i in range(4):
        _need(_head(path) == expected, 'HEAD_CHANGED')
        try:
            os.replace(tmp, path / 'HEAD')
            return
        except PermissionError as err:
            # A reader can briefly deny replacement on Windows. Never retry the CAD operation.
            if i == 3 or getattr(err, 'winerror', None) not in (5, 32, 33):
                raise
            time.sleep(.05)


def _cleanup(work, child):
    """Only known safe temporary copies. Failed or suspicious jobs remain quarantined."""
    with suppress(Exception):
        _directory(work)
        _need(child.parent == work and re.fullmatch('[0-9a-f]{32}', child.name), 'WORK_NAME')
        _directory(child)
        _need(child.resolve().parent == work.resolve(), 'WORK_PATH')
        for name in ('before', 'stage'):
            _scan(child / name)
        _need({p.name for p in child.iterdir()} == {'before', 'stage'}, 'UNEXPECTED_FILE')
        shutil.rmtree(child)


def _change(root, action, expected=None, reason='', source=None, build=None, verify=None):
    rev = old = None
    try:
        path = _history(root, action == 'init')
        with _writer(path):
            event = uuid.uuid4().hex
            log = path / 'events'
            try:
                existing = _head(path)
                if existing:
                    old = _read(path, existing)
                    rev = existing
                if action == 'init':
                    _need(rev is None, 'ALREADY_INITIALIZED')
                else:
                    _need(rev and type(expected) is str and expected == rev, 'STALE_REVISION')
                _need(type(reason) is str and 0 < len(reason.strip()) <= 512
                      and reason.isprintable(), 'INVALID_REASON')
                context = dict(action=action, previous=rev, transaction=event, reason=reason,
                               time_ns=time.time_ns(), approved=False)
                _new(log / (event + '.begin.json'), _bytes(context))
                parent = rev
                ref = None
                proof = None
                work = path / 'work' / event
                if action == 'rollback':
                    target = old['parent']
                    _need(target is not None, 'NO_PREDECESSOR')
                    ref = _read(path, target)
                    parent, snapshot, files = ref['parent'], ref['snapshot'], ref['files']
                    proof = ref['evidence']
                    context.update(restored=target)
                    state = 'ROLLED_BACK'
                elif action == 'init':
                    origin = _directory(source)
                    _need(path != origin and path not in origin.parents
                          and (origin == path.parent or origin not in path.parents), 'HISTORY_OVERLAP')
                    files = _scan(origin, skip=path)
                    snapshot = event
                    _copy(origin, path / 'data' / snapshot, files)
                    _need(files == _scan(origin, skip=path), 'SOURCE_CHANGED')
                    state = 'READY'
                else:
                    work.mkdir()
                    before, stage = work / 'before', work / 'stage'
                    _copy(path / 'data' / old['snapshot'], before, old['files'])
                    stage.mkdir()
                    built = build(before, stage)
                    _need(_consistent(built) and str(built.get('status')).upper() not in
                          ('HOLD', 'FAIL', 'ERROR', 'FAILED', 'BUSY', 'TIMEOUT', 'CANCELLED',
                           'UNKNOWN', 'ABORTED') and built.get('approved', False) is False,
                          'BUILD_FAILED')
                    _need(_scan(before) == old['files'], 'INPUT_EDIT')
                    files = _scan(stage)
                    proof = _proof(verify(stage), files)
                    _need(files == _scan(stage), 'VERIFIER_CHANGED_OUTPUT')
                    _need(_scan(before) == old['files'], 'INPUT_EDIT')
                    snapshot = event
                    _copy(stage, path / 'data' / snapshot, files)
                    _need(files == _scan(stage), 'STAGE_CHANGED')
                    state = 'REVIEW'
                record = dict(context, snapshot=snapshot, files=files, parent=parent, evidence=proof)
                data = _bytes(record)
                new = hashlib.sha256(data).hexdigest()
                _new(path / 'refs' / (new + '.json'), data)
                _read(path, new)
                if old:
                    _read(path, rev)
                answer = _answer(new, record, state, transaction=event)
                _publish(path, rev, new)
            except Exception as error:
                with suppress(Exception):
                    _new(log / (event + '.failed.json'), _bytes(dict(action=action, previous=rev,
                         reason=_message(error), time_ns=time.time_ns(), approved=False)))
                return _answer(rev, old, 'HOLD', reason=_message(error), transaction=event)
            if action == 'repair':
                _cleanup(path / 'work', work)
            return answer
    except Exception as error:
        return _answer(rev, old, 'HOLD', reason=_message(error))


def init(root, source):
    return _change(root, 'init', source=source, reason='initial snapshot')


def transact(root, expected, reason, build, verify):
    return _change(root, 'repair', expected, reason, build=build, verify=verify)


def rollback(root, expected):
    return _change(root, 'rollback', expected, 'restore previous local snapshot')
