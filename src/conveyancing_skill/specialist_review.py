"""Structured specialist review. No grants of authority or notice generation."""
from __future__ import annotations

import re

from .pack_assurance import AUCTION_CONTRACT_TOPICS
from .shared_facility_eval import iso_day
from .specialist_routes import LIST_FIELDS, MAP_FIELDS, NUMBER_FIELDS, ROUTES

TRANSITION = '2026-05-01'
EN_FORMS = 'https://www.gov.uk/guidance/assured-tenancy-forms'
WA_FORMS = 'https://www.gov.wales/renting-homes-forms-landlords'
WA_MODELS = 'https://www.gov.wales/renting-homes-model-written-statements'
WA_TAX = 'https://www.gov.wales/land-transaction-tax-overview'


def _text(value):
    return (isinstance(value, str) and value.strip() == value and bool(value) and value.isprintable()
            and value.casefold() not in ('unknown', 'missing', 'unconfirmed', 'pending', 'unverified',
                                         'n/a', 'none', 'tbc', 'disputed', 'uncertain', '?', '-'))


def _number(value):
    return type(value) is int and value >= 0


def _valid(key, value):
    if key.endswith('_date'):
        return iso_day(value)
    if key in LIST_FIELDS:
        return (isinstance(value, list) and bool(value) and all(map(_text, value))
                and len(value) == len(set(value)))
    if key in MAP_FIELDS:
        valid = iso_day if key in ('agreements', 'contracts') else _number
        return isinstance(value, dict) and bool(value) and all(_text(k) and valid(v) for k, v in value.items())
    if key in NUMBER_FIELDS:
        return _number(value)
    return _text(value)


def _auction(code, f, out, flag):
    if code == 'AU01':
        missing = sorted(set(AUCTION_CONTRACT_TOPICS) - set(f.get('reviewed_topics', [])))
        out['missing_topics'] = missing
        if missing:
            flag('Reconcile every auction topic before bidding.')
    if code == 'AU02' and f.get('exchange_state') == 'exchanged':
        out['event'] = 'already_exchanged'
        flag('Preserve prior exchange. Check binding terms, deadlines, interest and available remedies.')
    if code == 'AU03' and 'expected_lines' in f:
        expected, actual = f['expected_lines'], f.get('actual_lines', {})
        out['costs_pence'] = sum(expected.values())
        out['differences'] = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    if code == 'AU04':
        out['deadline'] = None
        out['deadline_basis'] = 'Review contract, receipt, service and calendar in the diary. No assumed adjustment.'
        if f.get('notice_date', '') > f.get('receipt_date', ''):
            flag('Notice postdates the supplied receipt.')
    if code == 'AU05':
        changed = (f.get('agreement_kind') == 'written_agreement' and 'contract_id' in f
                   and f['contract_id'] == f.get('agreement_contract') and 'original_date' in f
                   and f['original_date'] < f.get('replacement_date', ''))
        out['review_date'] = f.get('replacement_date' if changed else 'original_date')
        if not changed:
            flag('Keep the original date until a later date is agreed for this contract.')
    if code == 'AU06':
        contracts, agreements = f.get('contracts', {}), f.get('agreements', {})
        if agreements.keys() != contracts.keys() or len(contracts) < 2:
            flag('Reconcile each extension against the complete set of contracts.')
        out['contracts'] = {}
        for key, original in contracts.items():
            agreed = agreements.get(key, '') > original
            if not agreed:
                flag('An extension is absent or does not extend its original date.')
            out['contracts'][key] = dict(agreed=agreed, review_date=agreements[key] if agreed else original,
                                         waiver='unassessed', undertaking='unassessed', certificate='unassessed')


def _english(code, f, out, flag):
    out['source'] = EN_FORMS
    regime = f.get('regime')
    landlord = f.get('landlord_class')
    resident = f.get('resident_landlord')
    if landlord not in ('private', 'social') or resident not in ('yes', 'no'):
        flag('Establish the landlord class and residence evidence.')
    if regime not in ('assured_periodic', 'company', 'lodger', 'licence', 'excluded', 'social', 'transition'):
        flag('Obtain a reviewed English occupation classification.')
    if (regime == 'social') != (landlord == 'social'):
        flag('Reconcile the social housing route and actual landlord.')
    if regime == 'assured_periodic' and (resident != 'no' or f.get('contract_party') != f.get('actual_occupier')):
        flag('Check occupation, contractual parties and resident landlord before using the assured route.')
    if regime == 'lodger' and resident != 'yes':
        flag('Check residence evidence before treating an occupier as a lodger.')
    out['classification_for_review'] = regime
    if code in ('EN02', 'EN07', 'EN08'):
        service = f.get('service_date')
        period = ('prior' if service < TRANSITION else 'current') if service else None
        out['service_period'] = period
        if period != 'current' or regime != 'assured_periodic' or landlord != 'private':
            flag('Review the applicable historic or exceptional procedure. Do not default to a current form.')
        if not service or f.get('start_date', '') > service or f.get('form_review_date', '') > service:
            flag('Reconcile commencement, edition review and service dates.')
        if service and f.get('proceedings_date', service) < service:
            flag('Proceedings precede recorded service.')
    if code == 'EN09' and 'due_pence' in f and 'receipts_lines' in f:
        out['unreconciled_balance_pence'] = f['due_pence'] - sum(f['receipts_lines'].values())
    if code == 'EN15':
        out['disputed_pence'] = f.get('disputed_pence')
        if f.get('disputed_pence') != 0:
            flag('Keep disputed deductions outside the agreed total.')


def _welsh(code, f, out, flag):
    out['source'] = WA_TAX if code in ('WA01', 'WA02', 'WA03') else WA_FORMS if code == 'WA08' else WA_MODELS
    if 'regime' in out['required']:
        if f.get('regime') not in ('periodic_standard', 'fixed_standard', 'secure', 'converted'):
            flag('Verify the Welsh contract class.')
        if f.get('landlord_class') not in ('private', 'community'):
            flag('Check the landlord and occupation contract.')
        out['classification_for_review'] = f.get('regime')
    if code == 'WA08' and not re.fullmatch(r'RHW[1-9][0-9]*[A-Z]?', f.get('form_code', '')):
        flag('Verify the Welsh form identifier with the publisher. English forms cannot substitute.')
    for field in ('conversion_date', 'service_date'):
        if field in f and f[field] < f.get('start_date', ''):
            flag('Check the contract chronology.')
    if code in ('WA01', 'WA02', 'WA03'):
        out['tax_route'] = 'LTT_review' if not out['findings'] else None


def review(code, facts, jurisdiction):
    """Check one scoped record. A clean comparison still needs professional review."""
    if not isinstance(code, str) or code not in ROUTES:
        raise ValueError('Unknown specialist scenario')
    spec = ROUTES[code]
    errors = []
    flag = errors.append
    out = dict(code=code, findings=errors, authorised=False, external_actions=[],
               **{k: spec[k] for k in ('name', 'stage', 'action')}, required=list(spec['required']))
    if jurisdiction not in ('England', 'Wales') or (code.startswith('EN') and jurisdiction != 'England') or (
            code.startswith('WA') and jurisdiction != 'Wales'):
        flag('Resolve property jurisdiction before selecting a route.')
    if not isinstance(facts, dict):
        facts = {}
    if set(facts) - set(spec['required']):
        flag('Unexpected fields. Check scenario and scope.')
    f = {}
    for key in spec['required']:
        if not _valid(key, facts.get(key)):
            flag('Missing or invalid ' + key.replace('_', ' ') + '.')
        else:
            f[key] = facts[key]
    for key, value in spec['expected'].items():
        if key in f and f[key] != value:
            flag('Review ' + key.replace('_', ' ') + '.')
    for a, b in spec['matches']:
        if a in f and b in f and (set(f[a]) != set(f[b]) if a in LIST_FIELDS else f[a] != f[b]):
            flag('Mismatch between ' + a.replace('_', ' ') + ' and ' + b.replace('_', ' ') + '.')
    if code.startswith('AU'):
        _auction(code, f, out, flag)
    if code.startswith('EN'):
        _english(code, f, out, flag)
    if code.startswith('WA'):
        _welsh(code, f, out, flag)
    if code == 'XT01':
        out['mapping'] = {k: f.get(k) for k in ('cover_title', 'operative_estate')}
    if code == 'LN01' and len(f.get('titles', [])) < 2:
        flag('Confirm the complete multi-title security schedule.')
    distinct = {'LN01': ('permission_ref', 'schedule_ref'), 'LN11': ('principal', 'counterparty'),
                'LN13': ('retained_adviser', 'independent_adviser')}
    if code in distinct:
        a, b = distinct[code]
        if a in f and f[a] == f.get(b):
            flag('Check independence of ' + a.replace('_', ' ') + ' and ' + b.replace('_', ' ') + '.')
    for sequence in [('possession_date', 'inspection_date'), ('complaint_date', 'access_date', 'repair_date'),
                     ('inspection_date', 'review_date')]:
        dates = [f[key] for key in sequence if key in f]
        if dates != sorted(dates):
            flag('Reconcile chronology of ' + ', '.join(sequence) + '.')
    out['status'] = 'open' if errors else 'awaiting_review'
    return out
