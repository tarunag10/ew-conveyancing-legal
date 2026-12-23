"""Project one side of a residential file from append-only source observations."""
from copy import deepcopy
import re

from .matter_store import MatterError, digest, safe_id
from .residential_core import required, compare, SOURCES
from .residential_routes import ROUTES, evaluate


SCOPE = ('role', 'tenure', 'registration', 'financed')
FIELDS = {*SCOPE, 'id', 'routes', 'observations'}
SOURCE_TYPES = {
    **{'core_' + key: (key,) for key in SOURCES},
    'core_title': ('title', 'official_register', 'epitome'),
    'core_offer': ('offer', 'lender_offer', 'mortgage_offer'),
    'core_replies': ('replies', 'seller_replies'),
    'core_redemption': ('redemption', 'redemption_statement'),
    'core_searches': ('searches', 'search_report'),
    'operative_transfer_id': ('deed', 'transfer'),
    'transfer_plan_id': ('deed', 'transfer', 'transfer_plan'),
    'register_transfer_id': ('official_register',),
    'register_plan_id': ('official_register', 'title_plan'),
    'release_kind': ('discharge', 'ds1', 'eds1', 'official_register', 'release'),
    'release_charge_id': ('discharge', 'ds1', 'eds1', 'official_register', 'release'),
    'release_title': ('discharge', 'ds1', 'eds1', 'official_register', 'release'),
}


def check(ok, reason):
    if not ok:
        raise MatterError(reason)


def scope_keys(scope, routes):
    role, tenure, registration, financed = scope
    check(role in ('buyer', 'seller', 'lender') and tenure in ('freehold', 'leasehold', 'commonhold')
          and registration in ('registered', 'unregistered') and type(financed) is bool, 'Invalid residential scope')
    keys = list(required(*scope))
    check(isinstance(routes, list) and routes and all(isinstance(r, str) and r in ROUTES for r in routes)
          and len(set(routes)) == len(routes), 'Select unique RP01–RP25 routes')
    if 'RP25' in routes:
        check(tenure == 'commonhold', 'Use a commonhold scope for RP25')
    if {'RP21', 'RP22'}.intersection(routes):
        check(registration == 'unregistered', 'A first registration or unregistered route needs unregistered scope')
    if {'RP04', 'RP13', 'RP17', 'RP18', 'RP23'}.intersection(routes):
        check(financed, 'Selected residential route requires a financed scope')
    for route in routes:
        check(role in ROUTES[route]['roles'], 'Route outside the selected role: ' + route)
        keys.extend(ROUTES[route]['required'])
    return keys


def intake(m):
    """Return a private citation picker without paths or observed values."""
    return dict(matter_id=m['matter_id'], routes=ROUTES, sources=SOURCE_TYPES,
                core_fields={'core_' + key: row[1].split() for key, row in SOURCES.items()},
                documents=[dict(document_id=d['document_id'], revision=d.get('revision', 1),
                                sha256=d.get('sha256'), document_type=d.get('document_type'))
                           for d in m['documents'] if not d.get('superseded_by')])


def _read(m):
    history = m.get('residential')
    check(isinstance(history, list) and history, 'Record residential scope and evidence first')
    docs = {d['document_id']: d for d in m['documents']}
    ids, routes, latest = set(), set(), {}
    scope = None
    for batch in history:
        check(isinstance(batch, dict) and set(batch) == FIELDS, 'Invalid residential fields')
        key = safe_id(batch['id'])
        check(key not in ids, 'Repeated residential event ID')
        ids.add(key)
        supplied = tuple(batch[k] for k in SCOPE)
        keys = scope_keys(supplied, batch['routes'])
        check(scope is None or supplied == scope, 'Keep a separate file for each residential scope')
        scope = supplied
        check(m.get('roles') == [scope[0]], 'Residential matter must have one matching role')
        routes.update(batch['routes'])
        observations = batch['observations']
        check(isinstance(observations, dict) and set(observations) <= set(keys), 'Unexpected residential fact')
        for field, obs in observations.items():
            check(isinstance(obs, dict) and set(obs) == {'value', 'document_id', 'locator', 'revision', 'sha256'}
                  and isinstance(obs['document_id'], str) and obs['document_id'] in docs
                  and isinstance(obs['locator'], str) and obs['locator'].strip(), 'Invalid residential reference')
            doc = docs[obs['document_id']]
            check(type(obs['revision']) is int and obs['revision'] == doc.get('revision', 1)
                  and isinstance(obs['sha256'], str) and re.fullmatch('[0-9a-f]{64}', obs['sha256'])
                  and obs['sha256'] == doc.get('sha256'), 'Residential evidence revision mismatch')
            latest[field] = obs
    return scope, sorted(routes), latest


def check_profile(m, profile):
    role, tenure, registration, _ = (m['residential'][0][k] for k in SCOPE)
    if profile.endswith('-sale'):
        check(role == 'seller', 'A sale workflow requires a seller file')
    elif profile.endswith('-purchase'):
        check(role == 'buyer', 'A purchase workflow requires a buyer file')
    if profile.startswith('registered-freehold-'):
        check((tenure, registration) == ('freehold', 'registered'), 'Expected registered freehold scope')
    if profile.startswith('leasehold-'):
        check(tenure == 'leasehold', 'Expected leasehold scope')
    if profile in ('first-registration', 'unregistered-purchase'):
        check(registration == 'unregistered', 'Expected unregistered scope')


def validate(m):
    _read(m)
    if 'transaction' in m and isinstance(m['transaction'], dict) and isinstance(m['transaction'].get('profile'), str):
        check_profile(m, m['transaction']['profile'])


def append(m, batch):
    """Store cited revisions once, without letting a retry restore a superseded record."""
    check(isinstance(batch, dict) and set(batch) == FIELDS, 'Invalid residential batch')
    safe_id(batch['id'])
    history = m.get('residential', [])
    for previous in history:
        if previous['id'] == batch['id']:
            check(digest(previous) == digest(batch), 'Residential ID reused with changed content')
            return False
    candidate = dict(m, residential=[*history, deepcopy(batch)])
    if not history and m.get('roles') == []:
        candidate['roles'] = [batch['role']]
    validate(candidate)
    retired = {d['document_id'] for d in m['documents']
               if d.get('superseded_by') or d.get('review_state') == 'superseded'}
    check(all(o['document_id'] not in retired for o in batch['observations'].values()),
          'Cite the current residential evidence')
    m.update(roles=candidate['roles'], residential=candidate['residential'])
    return True


def cross_checks(code, facts):
    """Check that a matching pair also belongs to this file."""
    def value(key, field):
        row = facts.get(key)
        return row.get(field) if isinstance(row, dict) else None

    problems = []
    if code == 'RP01' and facts.get('register_plan_id') != value('core_title', 'plan'):
        problems.append('Compare the referenced plan with the title extent for this file.')
    if code == 'RP02':
        for key, field in [('charge_id', 'charges'), ('charged_title', 'estates')]:
            schedule = value('core_title', field)
            if not isinstance(schedule, list) or facts.get(key) not in schedule:
                problems.append('Verify ' + field + ' against the title schedule.')
    if code == 'RP04' and facts.get('offer_lender_id') != value('core_offer', 'lender'):
        problems.append('Identify the lender in the controlling offer.')
    date_key = {'RP05': 'sale_date', 'RP24': 'completion_date'}.get(code)
    if date_key and facts.get(date_key) != value('core_contract', 'completion_date'):
        problems.append('Compare the proposed date with the current contract.')
    return problems


def project(m):
    scope, routes, latest = _read(m)
    role, tenure, registration, financed = scope
    docs = {d['document_id']: d for d in m['documents']}
    facts, evidence = {}, []
    for key, obs in sorted(latest.items()):
        doc = docs[obs['document_id']]
        status = 'current'
        if doc.get('superseded_by') or doc.get('review_state') == 'superseded':
            status = 'superseded'
        elif key in SOURCE_TYPES and doc.get('document_type') not in SOURCE_TYPES[key]:
            status = 'wrong_source_type'
        else:
            facts[key] = obs['value']
        evidence.append(dict(key=key, status=status, **{k: v for k, v in obs.items() if k != 'value'}))

    core = required(*scope)
    # Re-labelling the same bytes cannot supply independent core sources.
    by_hash = {}
    for row in evidence:
        if row['key'] in core and row['status'] == 'current':
            by_hash.setdefault(row['sha256'], []).append(row)
    for rows in by_hash.values():
        if len(rows) > 1:
            for row in rows:
                row['status'] = 'duplicated_source'
                facts.pop(row['key'])
    findings = []
    for item in compare(*scope, {key: facts[key] for key in core if key in facts}):
        findings.append(dict(item, id='RES-' + item['id'], evidence_keys=list(core)))
    outcomes = []
    for code in routes:
        spec = ROUTES[code]
        fields = spec['required']
        concerns = evaluate(code, {k: facts[k] for k in fields if k in facts})
        concerns.extend(cross_checks(code, facts))
        outcomes.append(dict(id=code, name=spec['name'], stage=spec['stage'],
                             status='open' if concerns else 'awaiting_review', concerns=concerns,
                             required=list(fields), missing=[k for k in fields if k not in facts]))
        if concerns:
            findings.append(dict(id='RES-' + code, stage=spec['stage'], title=spec['name'] + '. ' + ' '.join(concerns),
                                 action=spec['action'], evidence_keys=list(fields) + {
                                     'RP01': ['core_title'], 'RP02': ['core_title'], 'RP04': ['core_offer'],
                                     'RP05': ['core_contract'], 'RP24': ['core_contract']}.get(code, [])))
    for item in findings:
        item['evidence_refs'] = [f"{o['document_id']} r{o['revision']} {o['locator']} ({o['status']})"
                                 for o in evidence if o['key'] in item['evidence_keys']]
    return dict(matter_id=m['matter_id'], jurisdiction=m['jurisdiction'], role=role, tenure=tenure,
                registration=registration, financed=financed, routes=routes, outcomes=outcomes, findings=findings,
                evidence=evidence, missing_core=[k for k in core if k not in facts],
                status='open' if findings else 'awaiting_review', authorised=False, external_actions=[])


def render(report, code):
    from .residential_drafts import drafts, seller_reply_template, lender_question_template
    if code == 'REPLY' and report['role'] == 'seller':
        return seller_reply_template()
    if code == 'REFERRAL' and report['role'] in ('buyer', 'lender') and 'RP04' in report['routes']:
        return lender_question_template()
    bundle = drafts(report)
    check(code in bundle, 'Draft outside the residential scope')
    return bundle[code]
