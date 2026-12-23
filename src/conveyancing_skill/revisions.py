"""Explicit replacement of evidence on an in-memory workbench snapshot.

Only the caller writes the audited snapshot. No identity, legal effect, review
or approval follows from adding a newer version of a document.
"""
from collections import defaultdict, deque
from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
import re

from .matter_store import MatterError, timestamp


def _check(ok, message):
    if not ok:
        raise MatterError(message)


def _index(rows, key):
    _check(isinstance(rows, list), f'Expected an array of records with {key}')
    result = {}
    for row in rows:
        value = row.get(key) if isinstance(row, dict) else None
        _check(isinstance(value, str) and value.strip() and value == value.strip() and value not in result,
               f'Invalid or duplicate {key}')
        result[value] = row
    return result


def _dependencies(m):
    requirements = _index(m.get('requirements', []), 'id')
    reverse = defaultdict(set)
    for rid, req in requirements.items():
        deps = req.get('conditional_requirements', [])
        _check(isinstance(deps, list) and all(isinstance(d, str) and d in requirements for d in deps)
               and len(deps) == len(set(deps)), 'Invalid or duplicate conditional dependency')
        for dep in deps:
            reverse[dep].add(rid)
    try:
        TopologicalSorter(reverse).prepare()
    except CycleError as exc:
        raise MatterError('Cyclic requirement dependency') from exc
    return reverse


def _observations(m):
    fields = m.get('fact_observations', {})
    _check(isinstance(fields, dict), 'Invalid observation register')
    for entries in fields.values():
        _check(isinstance(entries, list), 'Expected an observation array')
        for row in entries:
            _check(isinstance(row, dict), 'Expected an observation record')
            yield row


def _hash(doc):
    value = doc.get('sha256')
    _check(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'Expected a document SHA-256')
    return value


def _validate_history(m, docs):
    # Replay links in creation order. A version can have one prior and one successor.
    history = m.get('revision_history', [])
    _check(isinstance(history, list), 'Invalid revision history')
    parents, children = {}, {}
    for event in history:
        _check(isinstance(event, dict), 'Invalid replacement record')
        old, new = event.get('old_id'), event.get('new_id')
        _check(all(isinstance(i, str) and i in docs for i in (old, new))
               and old != new and old not in children and new not in parents and new not in children,
               'Ambiguous or reused document revision')
        before, after = docs[old], docs[new]
        _check(isinstance(event.get('at'), str) and event['at'].strip()
               and 'prior_review_state' in event, 'Missing replacement provenance')
        _check(before.get('document_type') == after.get('document_type')
               and before.get('review_state') == 'superseded'
               and before.get('logical_document_id') == after.get('logical_document_id')
               and event.get('old_sha256') == _hash(before) and event.get('new_sha256') == _hash(after)
               and before['sha256'] != after['sha256'], 'Inconsistent document replacement')
        _check(type(before.get('revision')) is int and type(event.get('revision')) is int
               and before['revision'] + 1 == event['revision'] == after.get('revision'),
               'Invalid revision sequence')
        prior = _index(event.get('prior_requirements'), 'id')
        _check(event.get('affected_requirements') == sorted(prior), 'Invalid requirement history')
        parents[new], children[old] = old, new
    for key, doc in docs.items():
        _check(doc.get('supersedes') == parents.get(key) and doc.get('superseded_by') == children.get(key),
               'Document links disagree with revision history')
        if key in parents or key in children or 'logical_document_id' in doc or 'revision' in doc:
            _check(type(doc.get('revision')) is int and isinstance(doc.get('logical_document_id'), str),
                   'Incomplete document version metadata')
            if key not in parents:
                _check(doc['revision'] == 1 and doc['logical_document_id'] == key, 'Invalid revision root')
    for obs in _observations(m):
        if not {'document_revision', 'document_sha256', 'superseded_by'}.intersection(obs):
            continue
        key = obs.get('document_id')
        _check(isinstance(key, str) and key in docs and type(obs.get('document_revision')) is int
               and obs['document_revision'] == docs[key].get('revision', 1)
               and obs.get('document_sha256') == _hash(docs[key])
               and obs.get('superseded_by') == children.get(key), 'Observation revision mismatch')


def validation_errors(m):
    """Validate optional version links without assigning versions to legacy files."""
    try:
        _check(isinstance(m, dict), 'Matter must be an object')
        _dependencies(m)
        _validate_history(m, _index(m.get('documents', []), 'document_id'))
    except MatterError as exc:
        return [str(exc)]
    return []


def _affected(m, old_id, reverse):
    candidates = _index(m.get('lender_condition_candidates', []), 'candidate_id')
    pending = deque()
    for req in m.get('requirements', []):
        refs = req.get('evidence_refs', [])
        _check(isinstance(refs, list) and all(isinstance(r, str) and r.strip() for r in refs),
               'Invalid evidence references')
        candidate = req.get('candidate_ref')
        _check(candidate is None or (isinstance(candidate, str) and candidate in candidates),
               'Unresolved candidate reference')
        if (old_id in (req.get('source_document_id'), req.get('lender_written_approval_ref'),
                       candidates.get(candidate, {}).get('source_document_id'))
                or any(r.split(maxsplit=1)[0] == old_id for r in refs)):
            pending.append(req['id'])
    visited = set()
    while pending:
        rid = pending.popleft()
        if rid not in visited:
            visited.add(rid)
            pending.extend(reverse.get(rid, ()))
    return visited


def _public(event):
    return {key: deepcopy(event[key]) for key in ('old_id', 'new_id', 'revision', 'affected_requirements')}


def summary(m):
    """Expose lineage and unresolved IDs, never historical decision contents."""
    return {'replacements': [_public(row) for row in m.get('revision_history', [])],
            'stale_requirements': sorted(r['id'] for r in m.get('requirements', [])
                                         if r.get('superseded') is True)}


def supersede(m, old_id, new_id):
    """Link a newly appended document to the previous active version, or refuse."""
    docs = _index(m.get('documents', []), 'document_id')
    _validate_history(m, docs)
    _check(all(isinstance(i, str) and i in docs and not any(c.isspace() for c in i)
               for i in (old_id, new_id)) and old_id != new_id, 'Expected distinct registered document IDs')
    old, new = docs[old_id], docs[new_id]
    _check(old.get('review_state') != 'superseded' and new.get('review_state') == 'unreviewed'
           and next(reversed(docs)) == new_id and not new.get('supersedes'),
           'Expected an active source and a newly appended unreviewed replacement')
    _hash(old)
    _check(isinstance(old.get('document_type'), str) and old['document_type'].strip()
           and old['document_type'] == new.get('document_type'), 'Document type mismatch')
    new_hash = _hash(new)
    _check(not any(d.get('sha256') == new_hash for key, d in docs.items() if key != new_id),
           'Duplicate document content')
    affected = _affected(m, old_id, _dependencies(m))
    changed = [r for r in m.get('requirements', []) if r['id'] in affected]
    revision = old.get('revision', 1) + 1
    logical_id = old.get('logical_document_id', old_id)
    event = dict(at=timestamp(), old_id=old_id, new_id=new_id, revision=revision,
                 old_sha256=old['sha256'], new_sha256=new['sha256'],
                 prior_review_state=old.get('review_state'), prior_requirements=deepcopy(changed),
                 affected_requirements=sorted(affected))

    # All refusal checks precede mutation. Keep prior references for explicit reassessment.
    old.update(review_state='superseded', superseded_by=new_id, logical_document_id=logical_id,
               revision=revision - 1)
    new.update(logical_document_id=logical_id, revision=revision, supersedes=old_id)
    for obs in _observations(m):
        key = obs.get('document_id')
        if key in (old_id, new_id):
            obs.update(document_revision=docs[key]['revision'], document_sha256=docs[key]['sha256'])
            if key == old_id:
                obs['superseded_by'] = new_id
    for req in changed:
        req.update(status='outstanding', superseded=True)
        for field in ('reviewed_by', 'reviewed_at', 'lender_decision_scope', 'lender_decision_date',
                      'decision_title_numbers', 'decision_requirement_id', 'decision_lender_id',
                      'decision_facility_id', 'lender_written_approval_ref'):
            req.pop(field, None)
    m.setdefault('revision_history', []).append(event)
    return _public(event)
