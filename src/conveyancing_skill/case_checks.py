"""Revision-aware scenario snapshots, scoped to one matter, route and subject."""
from copy import deepcopy
import re
from .matter_store import MatterError, safe_id, digest
from .leasehold_review import GATES


def require(ok, message):
    if not ok:
        raise MatterError(message)


def assess(code, facts, jurisdiction):
    require(isinstance(code, str) and isinstance(facts, dict) and jurisdiction in ('England', 'Wales'),
            'Expected scenario code, fact object and supported jurisdiction')
    if code == 'LHD':
        from .leasehold_review import intake
        return dict(intake(facts, jurisdiction), external_actions=[])
    if code.startswith('LH'):
        from .leasehold_review import review
    elif code.startswith(('CA', 'DV', 'CL')) or code == 'TAX':
        from .commercial_review import review
    else:
        from .specialist_review import review
    try:
        result = review(code, deepcopy(facts), jurisdiction)
    except (KeyError, TypeError, AttributeError, IndexError, ArithmeticError) as exc:
        raise MatterError('Malformed scenario facts for ' + code) from exc
    require(isinstance(result.get('findings'), list) and result.get('stage') and result.get('action'),
            'Malformed scenario result')
    result.update(authorised=False, external_actions=[])
    return result


def _rows(m):
    docs = {doc['document_id']: doc for doc in m['documents']}
    history = m.get('case_checks', [])
    require(isinstance(history, list), 'Invalid scenario history')
    ids, latest = set(), {}
    for item in history:
        require(isinstance(item, dict) and set(item) == {'id', 'code', 'subject', 'previous', 'facts', 'sources'},
                'Expected id, code, subject, previous, facts and sources')
        key = safe_id(item['id'])
        code = item['code']
        require(isinstance(code, str) and re.fullmatch('[A-Z]{2}[0-9]{2}|TAX|LHD', code), 'Invalid scenario code')
        subject = safe_id(item['subject'])
        scope = (code, subject)
        require(key not in ids and item['previous'] == latest.get(scope, {}).get('id'), 'Repeated ID or stale correction')
        ids.add(key)
        facts, sources = item['facts'], item['sources']
        require(isinstance(facts, dict) and isinstance(sources, dict) and set(facts) == set(sources),
                'Cite each supplied fact separately')
        for field, ref in sources.items():
            require(isinstance(ref, dict) and set(ref) == {'document_id', 'locator', 'sha256', 'revision'}
                    and isinstance(ref['document_id'], str) and ref['document_id'] in docs
                    and isinstance(ref['locator'], str) and ref['locator'].strip(), 'Invalid case evidence locator')
            doc = docs[ref['document_id']]
            require(isinstance(ref['sha256'], str) and re.fullmatch('[a-f0-9]{64}', ref['sha256'])
                    and ref['sha256'] == doc.get('sha256') and type(ref['revision']) is int
                    and ref['revision'] == doc.get('revision', 1), 'Case evidence revision mismatch')
            if field in GATES.get(code, ()):
                require(facts[field] == ref['document_id'] and doc.get('document_type') == field,
                        'Leasehold event needs its own matching document type and ID')
        latest[scope] = item
    return docs, latest


def append(m, item):
    require(isinstance(item, dict), 'Expected a scenario record')
    history = m.get('case_checks', [])
    for old in history:
        if old['id'] == item.get('id'):
            require(digest(old) == digest(item), 'Cannot rewrite scenario history')
            return False
    candidate = dict(m, case_checks=history + [deepcopy(item)])
    docs, _ = _rows(candidate)
    require(all(not retired(docs[r['document_id']]) for r in item['sources'].values()), 'Use current evidence')
    assess(item['code'], item['facts'], m['jurisdiction'])
    m['case_checks'] = candidate['case_checks']
    return True


def retired(doc):
    return bool(doc.get('superseded_by') or doc.get('review_state') == 'superseded')


def project(m):
    docs, latest = _rows(m)
    results = []
    for (code, subject), item in sorted(latest.items()):
        result = assess(code, item['facts'], m['jurisdiction'])
        stale = sorted(k for k, ref in item['sources'].items() if retired(docs[ref['document_id']]))
        if stale:
            # Never display a calculation or resolved gate based on an old instrument.
            result = dict(code=code, stage=result['stage'], name=result['name'], action=result['action'],
                          findings=['Reassess replaced evidence for ' + ', '.join(stale)])
        gates = GATES.get(code, ())
        hashes = [ref['sha256'] for k, ref in item['sources'].items() if k in gates]
        if len(set(hashes)) != len(hashes):
            result['findings'].append('Repeated document content cannot prove independent events.')
            result['gates'] = {gate: 'outstanding' for gate in gates}
        result.update(id='CASE-' + code + '-' + subject, subject=subject, event_id=item['id'],
                      sources=deepcopy(item['sources']), stale=stale, authorised=False, external_actions=[],
                      status='stale' if stale else 'open' if result['findings'] else 'awaiting_review')
        results.append(result)
    return results
