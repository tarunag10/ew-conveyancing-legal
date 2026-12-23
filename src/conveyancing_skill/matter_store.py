"""Private, local, evidence-led matter records. No remote I/O or approval actions.

Matter records are references and observations, not a case-management system.
A tamper-evident JSONL audit detects accidental edits, not privileged tampering.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import tempfile

SCHEMA_VERSION = '1.0.0'
SENSITIVE_KEYS = {'password','token','secret','account_number','sort_code','iban','bank_details'}
ALLOWED_JURISDICTIONS = {'England','Wales'}

class MatterError(ValueError):
    pass

def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def canonical(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')

def digest(obj) -> str:
    return sha256(canonical(obj)).hexdigest()

def safe_id(value: str) -> str:
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{2,79}', value):
        raise MatterError('Use a pseudonymous matter ID of 3-80 characters (letters, numbers, . _ -).')
    return value

def new_matter(matter_id: str, jurisdiction: str, transaction_type: str) -> dict:
    safe_id(matter_id)
    if jurisdiction not in ALLOWED_JURISDICTIONS:
        raise MatterError('Jurisdiction must be England or Wales')
    if not isinstance(transaction_type,str) or not transaction_type.strip():
        raise MatterError('Transaction type required')
    return {
        'schema_version': SCHEMA_VERSION,
        'matter_id': matter_id,
        'jurisdiction': jurisdiction,
        'transaction_type': transaction_type.strip(),
        'created_at': timestamp(),
        'roles': [],
        'documents': [],
        'fact_observations': {},
        'requirements': [],
        'lender_condition_candidates': [],
        'securities': [],
        'events': [],
        'dates': {},
        'financials': {},
        'registration': {},
        'execution': [],
        'specialist': {},
        'lender': {},
        'review': {'decision': 'pending', 'reviewer': None, 'reviewed_at': None},
        'external_actions': [],
        'warnings': ['Use only firm-approved storage; no encryption or access management is supplied by this package.'],
    }

def validate_matter(m: dict) -> list[str]:
    errors = []
    if not isinstance(m, dict): return ['Matter must be a JSON object']
    try: safe_id(m.get('matter_id'))
    except MatterError as exc: errors.append(str(exc))
    if 'building_society_executions' in m:
        from .engine import validate_observations
        try:
            validate_observations({'building_society_executions': m['building_society_executions']})
        except ValueError as exc:
            errors.append(str(exc))
    if not isinstance(m.get('jurisdiction'), str) or m['jurisdiction'] not in ALLOWED_JURISDICTIONS: errors.append('Unsupported jurisdiction')
    collections = {'documents': ('document_id', 'document'), 'requirements': ('id', 'requirement'),
                   'securities': ('id', 'security')}
    for key in (*collections, 'lender_condition_candidates', 'events', 'execution'):
        rows = m.get(key, [])
        if not isinstance(rows, list):
            errors.append(f'{key} must be an array')
        elif any(not isinstance(row, dict) for row in rows):
            errors.append(f'{key} entries must be objects')
        elif key in collections:
            field, label = collections[key]
            ids = [row.get(field) for row in rows]
            if any(not isinstance(v, str) or not v.strip() for v in ids):
                errors.append(f'Invalid {label} ID')
            elif len(ids) != len(set(ids)):
                errors.append(f'Duplicate {label} IDs')
    for key in ('fact_observations', 'dates', 'financials', 'registration', 'specialist', 'lender', 'review', 'post_completion'):
        if key in m and not isinstance(m[key], dict):
            errors.append(f'{key} must be an object')
    if not errors:
        from .revisions import validation_errors
        errors.extend(validation_errors(m))
        if 'enquiry_events' in m:
            from .enquiries import replay
            try:
                replay(m)
            except ValueError as exc:
                errors.append(str(exc))
        from .diary import Diary
        try:
            Diary().project(m)
        except MatterError as exc:
            errors.append(str(exc))
        financials = m.get('financials', {})
        if 'ledger' in financials:
            from .reconciliation import reconcile_lines
            try:
                reconcile_lines(financials)
            except MatterError as exc:
                errors.append(str(exc))
        if 'source_document_ids' in financials:
            ids = financials['source_document_ids']
            known = {doc['document_id'] for doc in m.get('documents', [])}
            if (not isinstance(ids, list) or not ids
                    or any(not isinstance(key, str) or key not in known for key in ids)
                    or len(set(ids)) != len(ids)):
                errors.append('Financial source IDs must be unique registered documents')
    if 'residential' in m and not errors:
        from .residential import validate
        try:
            validate(m)
        except ValueError as exc:
            errors.append(str(exc))
    if 'case_checks' in m and not errors:
        from .case_checks import project
        try:
            project(m)
        except ValueError as exc:
            errors.append(str(exc))
    if 'transaction' in m and not errors:
        from .transaction import validate_log
        try:
            validate_log(m)
        except (MatterError, ValueError) as exc:
            errors.append(str(exc))
    for k in SENSITIVE_KEYS:
        if k in m: errors.append(f'Unexpected sensitive root field: {k}')
    return errors

def read_matter(path: str|Path) -> dict:
    file=Path(path)
    with _matter_lock(file):
        _recover_pending(file)
        m=json.loads(file.read_text(encoding='utf-8'))
        history = _audit_events(audit_path(file))
        if not history or history[-1]['new_matter_hash'] != digest(m):
            raise MatterError('Missing or mismatched matter audit. Preserve the files and review before use.')
    issues=validate_matter(m)
    if issues: raise MatterError('; '.join(issues))
    return m

def audit_path(path: str|Path) -> Path:
    file=Path(path)
    return file.with_name(file.name + '.audit.jsonl')

def _journal_path(file: Path) -> Path:
    return file.with_name(file.name + '.pending.json')

@contextmanager
def _matter_lock(file: Path):
    # Keep the lock file in place; unlinking it would let later writers lock a
    # different inode while existing writers still hold the original lock.
    target=file.with_name(file.name + '.lock')
    flags=os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0)
    if target.is_symlink():
        raise MatterError('Refusing to follow a matter lock symlink')
    fd=os.open(target, flags, 0o600)
    try:
        if os.name == 'nt':
            import msvcrt
            # Windows permits locking a byte range beyond the end of the file.
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)

def _sync_directory(path: Path):
    if os.name == 'nt':
        # Python does not expose a portable Windows directory fsync.
        return
    fd=os.open(path, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def publish_text(file: Path, data: str) -> None:
    # Publish a complete private export without replacing any existing entry.
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _atomic_text(file, data, exclusive=True)


def _atomic_text(file: Path, data: str, *, exclusive=False) -> None:
    fd,name=tempfile.mkstemp(prefix='.matter-', suffix='.tmp', dir=file.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if exclusive:
            os.link(temp, file)
        else:
            os.replace(temp, file)
        _sync_directory(file.parent)
    finally:
        temp.unlink(missing_ok=True)

def _matter_hash(file: Path) -> str|None:
    return digest(json.loads(file.read_text(encoding='utf-8'))) if file.exists() else None

def _audit_events(audit: Path) -> list[dict]:
    if not audit.exists():
        return []
    events=[]
    prev='GENESIS'
    last_hash=None
    for line in audit.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        event=json.loads(line)
        _check_event(event, len(events)+1, prev, last_hash)
        events.append(event)
        prev=event['event_hash']
        last_hash=event['new_matter_hash']
    return events

def _check_event(event, seq, prev, old_hash):
    if not isinstance(event, dict):
        raise MatterError('Invalid audit event')
    stripped=dict(event)
    expected=stripped.pop('event_hash', None)
    if digest(stripped)!=expected or event.get('prev_hash')!=prev or event.get('seq')!=seq:
        raise MatterError(f'Hash-chain mismatch at event {seq}')
    if event.get('old_matter_hash')!=old_hash or not isinstance(event.get('new_matter_hash'),str):
        raise MatterError(f'Matter revision mismatch at event {seq}')

def _write_audit(path: Path, events: list[dict]) -> None:
    _atomic_text(audit_path(path), ''.join(json.dumps(e,ensure_ascii=False,sort_keys=True)+'\n' for e in events))

def _recover_pending(file: Path) -> None:
    journal=_journal_path(file)
    if not journal.exists():
        return
    event=json.loads(journal.read_text(encoding='utf-8'))
    history=_audit_events(audit_path(file))
    current=_matter_hash(file)
    if history and history[-1]==event:
        if current!=event['new_matter_hash']:
            raise MatterError('Interrupted update does not match the audited record; retain all files for review')
    else:
        prior=history[-1] if history else None
        _check_event(event, len(history)+1, prior['event_hash'] if prior else 'GENESIS',
                     prior['new_matter_hash'] if prior else None)
        if current==event['new_matter_hash']:
            _write_audit(file, [*history,event])
        elif current!=event['old_matter_hash']:
            raise MatterError('Interrupted update does not match either audited revision; retain all files for review')
    journal.unlink()
    _sync_directory(file.parent)

def verify_audit(path: str|Path, check_current: bool=True) -> dict:
    file=Path(path)
    count=0
    if not file.parent.exists():
        return {'valid':False,'error':'Audit log missing','events':0}
    try:
        with _matter_lock(file):
            _recover_pending(file)
            events=_audit_events(audit_path(file))
            count=len(events)
            last=events[-1]['new_matter_hash'] if events else None
            if not events:
                return {'valid':False,'error':'Audit log missing or empty','events':0}
            if check_current and _matter_hash(file)!=last:
                return {'valid':False,'error':'On-disk matter differs from last audited revision','events':count}
        return {'valid':True,'events':count,'last_matter_hash':last,'warning':'Detects alteration, not authenticity or legal approval.'}
    except (ValueError,KeyError,OSError) as e:
        return {'valid':False,'error':str(e),'events':count}

def write_matter(path: str|Path,m:dict, action:str='revision',detail:dict|None=None, *, expected_revision:str|None=None) -> dict:
    issues=validate_matter(m)
    if issues:
        raise MatterError('; '.join(issues))
    file=Path(path)
    file.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with _matter_lock(file):
        _recover_pending(file)
        history=_audit_events(audit_path(file))
        old=json.loads(file.read_text(encoding='utf-8')) if file.exists() else None
        old_hash=digest(old) if old is not None else None
        prior=history[-1] if history else None
        if (prior['new_matter_hash'] if prior else None)!=old_hash:
            raise MatterError('Matter audit failed: refusing overwrite')
        if old_hash!=expected_revision:
            raise MatterError('Matter changed or already exists; reload and review before retrying')
        if old is not None and old.get('review',{}).get('decision') in ('approved','lawyer-approved'):
            raise MatterError('Cannot automatically overwrite a lawyer-approved matter')
        if old and old.get('enquiry_events'):
            prior_events = old['enquiry_events']
            if m.get('enquiry_events', [])[:len(prior_events)] != prior_events:
                raise MatterError('Cannot rewrite enquiry history')
        event={'seq':len(history)+1,'at':timestamp(),'action':action,
               'prev_hash':prior['event_hash'] if prior else 'GENESIS','old_matter_hash':old_hash,
               'new_matter_hash':digest(m),'detail':detail or {}}
        event['event_hash']=digest(event)
        # The journal only contains the audit event, not a second matter copy.
        # Readers and writers recover an interrupted transaction under the lock.
        journal=_journal_path(file)
        _atomic_text(journal, json.dumps(event,ensure_ascii=False,sort_keys=True)+'\n')
        _atomic_text(file,json.dumps(m,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
        _write_audit(file, [*history,event])
        journal.unlink()
        _sync_directory(file.parent)
        return {'path':str(file),'matter_id':m['matter_id'],'audit_event':event['seq'],'integrity':True}
