"""Read-only transaction projection and append-only, evidence-bound work records."""
from datetime import date
from html import escape
import json

from .engine import workflow
from .matter_lifecycle import post_completion, security_map
from .matter_rules import issue, review
from .matter_store import MatterError, digest, safe_id

FIELDS = {
    'review': {'decision'},
    'retract': {'record_id'},
    'event': {'event'},
    'deed': {'required_id'},
    'register': {'title_number', 'lender_id', 'other_entries'},
    'instruction': set(),
    'lender_response': set(),
}
EVENTS = {'exchange': 'exchanged', 'completion': 'completed', 'registration': 'submitted'}
COMMON = {'id', 'stage', 'kind', 'reviewer', 'date', 'note', 'references'}
SCOPE = {
    'mortgage': ('lender', 'requirements', 'securities'),
    'precompletion': ('financials', 'execution', 'dates'),
    'registration': ('registration', 'securities', 'lender'),
    'closure': ('post_completion', 'registration', 'financials'),
    'intake': ('roles', 'jurisdiction', 'transaction_type'),
}


def require(condition, message):
    if not condition:
        raise MatterError(message)


def check_date(value):
    require(isinstance(value, str) and date.fromisoformat(value).isoformat() == value,
            'Expected YYYY-MM-DD')


def scope(m, row):
    keys = SCOPE.get(row['stage'], ())
    inputs = {key: m.get(key) for key in keys}
    if 'residential' in m:
        from .residential import CROSS_SOURCES, ROUTES, SOURCES
        stage = row['stage']
        active = {code for batch in m['residential'] for code in batch['routes'] if ROUTES[code]['stage'] == stage}
        relevant = {key for code in active for key in ROUTES[code]['required']}
        relevant.update(key for code in active for key in CROSS_SOURCES.get(code, ()))
        relevant.update('core_' + key for key, spec in SOURCES.items() if spec[0] == stage)
        inputs['residential'] = [(b['id'], k, v) for b in m['residential']
                                 for k, v in sorted(b['observations'].items()) if k in relevant]
    if 'case_checks' in m:
        from .case_checks import project as checks
        dependencies = [(r['event_id'], r['stale']) for r in checks(m) if r['stage'] == row['stage']]
        if dependencies:
            inputs['case_checks'] = dependencies
    return digest(inputs)


def validate_log(m):
    log = m['transaction']
    require(isinstance(log, dict) and set(log) == {'profile', 'records'}
            and isinstance(log['profile'], str) and isinstance(log['records'], list), 'Invalid transaction log')
    stages = {s['id'] for s in workflow(log['profile'])['stages']}
    docs = {d['document_id']: d for d in m['documents']}
    seen = set()
    retractable = {}
    for row in log['records']:
        require(isinstance(row, dict) and isinstance(row.get('kind'), str)
                and row['kind'] in FIELDS, 'Unknown transaction record')
        kind = row['kind']
        require(set(row) == COMMON | FIELDS[kind] | {'scope_hash'}, 'Incorrect transaction fields')
        require(all(isinstance(v, str) and v.strip() for k, v in row.items() if k != 'references'),
                'Non-empty transaction text required')
        require(safe_id(row['id']) not in seen and row['stage'] in stages, 'Duplicate ID or invalid stage')
        seen.add(row['id'])
        check_date(row['date'])
        refs = row['references']
        require(isinstance(refs, list) and refs, 'Evidence required')
        for ref in refs:
            require(isinstance(ref, dict) and set(ref) == {'document_id', 'locator', 'sha256', 'revision'}
                    and isinstance(ref['locator'], str) and ref['locator'].strip()
                    and isinstance(ref['document_id'], str) and ref['document_id'] in docs,
                    'Invalid evidence locator')
            doc = docs[ref['document_id']]
            require(ref['sha256'] and ref['sha256'] == doc.get('sha256')
                    and type(ref['revision']) is int and ref['revision'] == doc.get('revision', 1),
                    'Evidence revision mismatch')
        stage = row['stage']
        if kind in ('register', 'deed', 'event'):
            retractable[row['id']] = stage
        if kind == 'retract':
            require(retractable.pop(row['record_id'], None) == stage,
                    'Retraction requires a prior unretracted register, deed or event in the same stage')
        elif kind == 'review':
            require(row['decision'] in ('reviewed', 'reopened', 'not_applicable'), 'Invalid review decision')
        elif kind == 'event':
            require(EVENTS.get(stage) == row['event'], 'Invalid transaction event')
        elif kind == 'deed':
            require(stage == 'title' and row['required_id'] not in [r['document_id'] for r in refs],
                    'Expected independent deed reference')
        elif kind == 'register':
            require(stage == 'registration' and row['other_entries'] in ('matched', 'disputed', 'unknown')
                    and docs[refs[0]['document_id']]['document_type'] == 'official_register',
                    'Expected official register and comparison')


def record(m, profile, rows):
    """Append a batch atomically. Repeating identical records has no effect."""
    require(isinstance(rows, list) and rows, 'Expected a non-empty array')
    log = m.get('transaction', {'profile': profile, 'records': []})
    require(profile == log['profile'], 'Transaction profile mismatch')
    docs = {d['document_id']: d for d in m['documents']}
    previous = {r['id']: r for r in log['records']}
    added = []
    for raw in rows:
        require(isinstance(raw, dict) and isinstance(raw.get('stage'), str)
                and isinstance(raw.get('references'), list), 'Invalid transaction record')
        key = safe_id(raw.get('id'))
        if key in previous:
            old = previous[key]
            original = {k: v for k, v in old.items() if k != 'scope_hash'}
            original['references'] = [{k: r[k] for k in ('document_id', 'locator')} for r in old['references']]
            require(raw == original, 'Record ID reused with changed content')
            continue
        require('scope_hash' not in raw, 'Scope is computed locally')
        refs = []
        for ref in raw['references']:
            require(isinstance(ref, dict) and set(ref) == {'document_id', 'locator'}
                    and isinstance(ref['document_id'], str), 'Expected document ID and locator')
            doc = docs.get(ref['document_id'])
            require(doc and not doc.get('superseded_by') and doc.get('review_state') != 'superseded',
                    'Current evidence required')
            refs.append(dict(ref, sha256=doc.get('sha256'), revision=doc.get('revision', 1)))
        row = dict(raw, references=refs, scope_hash=scope(m, raw))
        previous[key] = row
        added.append(row)
    updated = dict(log, records=log['records'] + added)
    validate_log(dict(m, transaction=updated))
    m['transaction'] = updated
    return len(added)


def route(key):
    for prefixes, stage in [
        (('REG-', 'DIARY-registration', 'DIARY-requisition', 'DIARY-mr01'), 'registration'),
        (('SEC-', 'LENDER-', 'REQ-'), 'mortgage'),
        (('ENQUIRY-',), 'exchange'), (('FUNDS-', 'EXEC-', 'BUILDING-', 'DIARY-priority'), 'precompletion'),
        (('DIARY-sdlt', 'DIARY-ltt'), 'tax'), (('SP-', 'FACT-', 'TITLE-'), 'title'),
        (('LEGAL-', 'POST-'), 'closure'),
    ]:
        if key.startswith(prefixes):
            return stage
    return 'intake'


def transaction(m, profile, as_of, directory=None):
    check_date(as_of)
    plan = workflow(profile)
    if 'residential' in m:
        from .residential import check_profile
        check_profile(m, profile)
    log = m.get('transaction', {'profile': profile, 'records': []})
    require(log['profile'] == profile, 'Transaction profile mismatch')
    validate_log(dict(m, transaction=log))
    supplied_titles = m.get('registration', {}).get('title_numbers', [])
    require(isinstance(supplied_titles, list) and all(isinstance(t, str) and t.strip() for t in supplied_titles)
            and all(isinstance(s.get('title_number') or '', str) for s in m.get('securities', [])),
            'Invalid title schedule')
    result = review(m, directory)
    result.pop('generated_at')
    matches = result['lender'].get('matches', []) if result['lender'] else []
    post = post_completion(m, as_of, matches[0] if len(matches) == 1 else None)
    docs = {d['document_id']: d for d in m['documents']}
    stages = {s['id']: dict(id=s['id'], title=s['title'], dependencies=s['dependencies'],
                            outputs=s['expected_outputs'], checks=s['mandatory_tasks'],
                            applicability='unassessed', records=[], issue_ids=[], action_ids=[],
                            decision=None, status='outstanding') for s in plan['stages']}
    actions = {}
    for item in result['actions']:
        key = item['issue_id']
        if key not in actions or item['deadline']:
            actions[key] = item

    def flag(key, message, action, refs):
        result['issues'].append(issue(key, message, 'high', refs, action))
        actions[key] = dict(issue_id=key, action=action, deadline=None, owner=None, status='outstanding')

    registers = {}
    deeds = {}
    events = set()
    retired = {r['record_id']: r['id'] for r in log['records'] if r['kind'] == 'retract'}
    for row in log['records']:
        stage = stages[row['stage']]
        stale = any(docs[r['document_id']].get('superseded_by') for r in row['references'])
        if row['kind'] in ('review', 'register'):
            stale = stale or scope(m, row) != row['scope_hash']
        item = dict(row, stale=stale, retracted_by=retired.get(row['id']))
        stage['records'].append(item)
        if item['retracted_by']:
            continue
        if row['kind'] == 'retract' and stale:
            flag('HISTORY-' + row['id'], 'Retraction evidence superseded',
                 'Recheck the correction against current evidence.', row['references'])
        if row['kind'] == 'review':
            stage['decision'] = item
        elif row['kind'] == 'event' and not stale:
            events.add(row['stage'])
        elif row['kind'] == 'register':
            registers[row['title_number']] = item
        elif row['kind'] == 'deed':
            deeds[row['required_id']] = item

    for key, row in deeds.items():
        doc = docs.get(key)
        while doc and doc.get('superseded_by'):
            doc = docs[doc['superseded_by']]
        decision = stages['title']['decision']
        if row['stale'] or not doc or doc.get('document_type') != 'deed':
            flag('TITLE-DEED-' + key, 'Unresolved extent. Missing or stale deed evidence for ' + key,
                 'Obtain the operative deed and plan and check the referring entry.', row['references'])
        elif not decision or decision['stale'] or decision['decision'] != 'reviewed' or not any(
                r['document_id'] == doc['document_id'] for r in decision['references']):
            flag('TITLE-DEED-' + key, 'Deed received, extent review outstanding for ' + key,
                 'Check deed, plan and title extent.', row['references'])

    titles = set(supplied_titles)
    titles.update(s['title_number'] for s in m.get('securities', []) if s.get('title_number'))
    lender = m.get('lender', {}).get('id')
    comparison = {}
    for title in sorted(titles | registers.keys()):
        row = registers.get(title)
        if title not in titles:
            state = 'unexpected_title'
        elif not row or row['stale']:
            state = 'stale' if row else 'missing'
        elif not lender:
            state = 'expected_lender_unknown'
        elif row['lender_id'] != lender:
            state = 'wrong_lender'
        else:
            state = row['other_entries']
        comparison[title] = state
        if state != 'matched':
            flag('REG-COMPARE-' + title, title + ' register comparison: ' + state,
                 'Check official entries against intended ownership, lender, rank and restrictions.',
                 row['references'] if row else [])
    if not titles:
        flag('REG-SCOPE', 'Title scope unconfirmed', 'Confirm intended title set.', [])

    independent = ('tax', 'notices', 'undertakings')
    proof = [t['evidence_ref'] for t in post['tasks'] if t['id'] in independent]
    for task in post['tasks']:
        ref = task['evidence_ref']
        doc = docs.get(ref) if isinstance(ref, str) else None
        if task['id'] == 'final_register' and (not doc or doc.get('document_type') != 'official_register'
                                              or not comparison or set(comparison.values()) != {'matched'}):
            doc = None
        if task['id'] in independent and (proof.count(ref) > 1 or ref == m.get('registration', {}).get('filing_acknowledgement')):
            doc = None
        task['current_evidence'] = bool(doc and not doc.get('superseded_by'))
        if task['status'] not in ('completed', 'accepted', 'registered') or not task['current_evidence']:
            key = 'POST-' + task['id']
            flag(key, 'Outstanding evidence: ' + task['title'], task['title'], [])
            actions[key].update(deadline=task['deadline'], owner=task['owner'])
    post['outstanding'] = sum('POST-' + t['id'] in actions for t in post['tasks'])
    targets = {}
    if 'residential' in m:
        from .residential import project
        result['residential'] = project(m)
        targets = {f['id']: f['stage'] for f in result['residential']['findings']}
    if 'case_checks' in m:
        from .case_checks import project as checks
        result['case_checks'] = checks(m)
        targets.update({r['id']: r['stage'] for r in result['case_checks']})
    for item in result['issues']:
        key = item['id']
        ids = stages[targets.get(key, route(key))]['issue_ids']
        if key not in ids:
            ids.append(key)
    for key, action in actions.items():
        target = targets.get(key, route(key))
        stages[target]['action_ids'].append(key)
        action['past_due'] = bool(action['deadline'] and action['deadline'] < as_of)
    for key, stage in stages.items():
        decision = stage['decision']
        stage['waiting_for'] = [d for d in stage['dependencies']
                                if stages[d]['status'] not in ('reviewed', 'not_applicable')]
        if decision and not decision['stale']:
            stage['applicability'] = 'not_applicable' if decision['decision'] == 'not_applicable' else 'applicable'
        if decision and decision['stale']:
            stage['status'] = 'stale'
        elif stage['issue_ids'] or stage['waiting_for']:
            stage['status'] = 'blocked'
        elif decision:
            stage['status'] = decision['decision']
            if key in EVENTS and key not in events and decision['decision'] == 'reviewed':
                stage['status'] = 'event_outstanding'
        stage['event_recorded'] = key in events
    result.update(profile=profile, as_of=as_of, matter_revision=digest(m), stages=list(stages.values()),
                  issue_count=len(result['issues']), actions=list(actions.values()), security=security_map(m),
                  post_completion=post, register_comparison=comparison, closure_authorised=False)
    if any(i['severity'] == 'high' for i in result['issues']) and result['risk_level'] != 'critical':
        result['risk_level'] = 'high'
    return result


def offline(report):
    """Render only static text. Keep the full projection available for keyboard search."""
    def e(value):
        return escape(str(value))

    def details(title, value):
        return ('<details><summary>' + e(title) + '</summary><pre>'
                + e(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)) + '</pre></details>')

    parts = ['''<!doctype html><html lang="en-GB"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Transaction review</title><style>
body{font:1.35rem/1.55 system-ui;margin:auto;max-width:55rem;padding:1rem;overflow-wrap:anywhere}
pre{white-space:pre-wrap;font-size:1em}section{border-top:2px solid;padding-block:1rem}
summary{cursor:pointer;font-weight:bold}a:focus,summary:focus{outline:4px solid}
</style><main><h1>Transaction review</h1>''',
             f"<p>{e(report['matter_id'])} · {e(report['profile'])} · Diary date {e(report['as_of'])}</p>",
             '<p>Private working record. No authority to exchange, release funds, file or close.</p>',
             f"<p>{report['issue_count']} findings. Highest risk {e(report['risk_level'])}.</p>",
             '<nav aria-label="Stages"><ol>']
    for stage in report['stages']:
        parts.append(f"""<li><a href="#{e(stage['id'])}">{e(stage['title'])}</a> · {e(stage['status'])}</li>""")
    parts.append('</ol></nav>')
    actions = {a['issue_id']: a for a in report['actions']}
    for stage in report['stages']:
        parts.append(f"""<section id="{e(stage['id'])}"><h2>{e(stage['title'])}</h2>
<p>Status {e(stage['status'])}. Waiting for {e(', '.join(stage['waiting_for']) or 'no preceding stage')}.</p>""")
        if stage['event_recorded']:
            parts.append('<p>Event recorded separately.</p>')
        for finding in report['issues']:
            if finding['id'] in stage['issue_ids']:
                parts.append(f"<p><strong>{e(finding['severity'])} · {e(finding['id'])}</strong> {e(finding['title'])}</p>")
        for key in stage['action_ids']:
            action = actions[key]
            parts.append(f"<p>{e(action['action'])} · {e(action['owner'] or 'Unassigned')} · "
                         f"{e(action['deadline'] or 'No date')} {'(past due)' if action['past_due'] else ''}</p>")
        parts.append(details('Checks, outputs and evidence history', stage))
        parts.append('</section>')
    for key in ('register_comparison', 'financial_reconciliation', 'deadlines', 'requirements', 'enquiries',
                'security', 'post_completion', 'issues', 'authority_sources', 'limitations'):
        parts.append(details(key.replace('_', ' ').capitalize(), report[key]))
    if 'case_checks' in report:
        parts.append(details('Scenario evidence and checks', report['case_checks']))
    if 'residential' in report:
        parts.append(details('Residential evidence and checks', report['residential']))
    parts.append('</main></html>')
    return '\n'.join(parts)
