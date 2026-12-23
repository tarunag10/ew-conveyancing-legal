"""Leasehold comparisons on structured, independently cited observations."""
from datetime import date, timedelta
from .building_safety import preflight

# Each tuple identifies independent records to compare, never a legal conclusion.
ROUTES = {
    'LH01': ('Flat purchase', 'compare signed plan', [1, 2, 3], [('advertised_spaces', 'demised_spaces')]),
    'LH02': ('Flat sale', 'request current pack', [6, 7, 14, 15, 25], [('requested_items', 'reply_items'), ('manager', 'respondent')]),
    'LH03': ('Short lease', 'recompute from operative date', [4], [('operative_start', 'reported_start')]),
    'LH04': ('Rent review', 'refer lender implications', [8], [('lease_formula', 'reported_formula'), ('rent_pence', 'disclosed_pence')]),
    'LH05': ('Major works', 'agree allocation', [10, 11], [('estimate_pence', 'allocated_pence')]),
    'LH06': ('Service charge', 'evidence settlement', [9, 12, 35], [('arrears_pence', 'settled_pence')]),
    'LH07': ('Insurance', 'verify policy schedule', [13, 30], [('block', 'insured_block')]),
    'LH08': ('Transfer restriction', 'obtain named issuer confirmation', [16, 18, 19], [('named_issuer', 'actual_issuer')]),
    'LH09': ('Alterations', 'review remedy', [5, 17], [('alterations', 'licensed_works')]),
    'LH10': ('Management company', 'check replacement process', [20, 24], [('company', 'share_issuer')]),
    'LH11': ('Remediation', 'route specialist assessment', [26, 27, 28, 29], [('building', 'assessment_building')]),
    'LH12': ('Lease extension', 'verify notice and valuation', [31, 32], [('notice_date', 'service_record_date')]),
    'LH13': ('Enfranchisement', 'check qualifying interests', [33], [('participants', 'confirmed_interests')]),
    'LH14': ('Right to manage', 'request plan and unit schedule', [34], [('plan_units', 'scheduled_units')]),
    'LH15': ('Notice of charge', 'retain service task', [21, 22, 23], [('charge', 'acknowledged_charge'), ('recipient', 'acknowledging_party')]),
}
EXTRA = {
    'LH02': 'pack_date required_since',
    'LH03': 'years stated_expiry as_of',
    'LH05': 'allocation_status',
    'LH06': 'seller_pence buyer_pence total_pence reserve_pence',
    'LH07': 'cover_start cover_end completion_date',
    'LH10': 'share_status',
    'LH11': 'height_cm storeys remediation_plan funding_record lender_review',
    'LH12': 'valuer_ref eligibility_ref deadline_ref',
    'LH13': 'eligibility_ref valuation_ref',
    'LH14': 'eligibility_ref',
}
GATES = {
    'LH08': ('licence_request', 'consent', 'covenant', 'certificate'),
    'LH09': ('licence_request', 'consent'),
    'LH10': ('membership', 'share_certificate'),
    'LH11': ('fire_assessment', 'landlord_certificate', 'leaseholder_certificate'),
    'LH12': ('notice', 'service'),
    'LH15': ('notice', 'service', 'receipt'),
}
LISTS = set('advertised_spaces demised_spaces requested_items reply_items alterations licensed_works participants confirmed_interests plan_units scheduled_units'.split())
DATES = set('operative_start reported_start pack_date required_since stated_expiry as_of cover_start cover_end completion_date notice_date service_record_date'.split())


def text(value):
    return (isinstance(value, str) and value.isprintable() and value.strip() == value
            and value.casefold() not in ('', 'unknown', 'unverified', 'pending', 'none', 'missing', 'n/a', '?'))


def valid(key, value):
    if key in LISTS:
        return isinstance(value, list) and bool(value) and all(map(text, value)) and len(set(value)) == len(value)
    if key in DATES:
        try:
            return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    if key.endswith('_pence'):
        return type(value) is int and value >= 0
    if key in ('years', 'height_cm', 'storeys'):
        return type(value) is int and value > 0
    return text(value)


def review(code, facts, jurisdiction):
    if code not in ROUTES or not isinstance(facts, dict) or jurisdiction not in ('England', 'Wales'):
        raise ValueError('Invalid leasehold review scope')
    name, action, outputs, pairs = ROUTES[code]
    gates = GATES.get(code, ())
    fields = [k for pair in pairs for k in pair] + EXTRA.get(code, '').split()
    issues = []
    result = dict(code=code, name=name, action=action, findings=issues, authorised=False,
                  stage='registration' if code == 'LH15' else 'leasehold',
                  required=fields + list(gates), outputs=[f'LHD{i:03}' for i in outputs])
    unknown = set(facts) - set(result['required'])
    if code == 'LH11':
        unknown.discard('building_safety')
    if unknown:
        issues.append('Check unexpected leasehold fields.')
    bad = {k for k in fields if not valid(k, facts.get(k))}
    issues.extend('Missing or invalid ' + k for k in fields if k in bad)
    for a, b in pairs:
        if bad.isdisjoint((a, b)):
            left, right = facts[a], facts[b]
            if (set(left) != set(right) if a in LISTS else left != right):
                issues.append(f'Compare {a} with {b}.')
    result['gates'] = {}
    for key in gates:
        ref = facts.get(key)
        independent = text(ref) and sum(facts.get(k) == ref for k in gates) == 1
        result['gates'][key] = 'recorded' if independent else 'outstanding'
        if not independent:
            issues.append('Obtain separate evidence for ' + key)
    if not bad:
        f = facts
        if code == 'LH02' and f['pack_date'] < f['required_since']:
            issues.append('Management replies predate the required evidence period.')
        if code == 'LH03':
            start = date.fromisoformat(f['operative_start'])
            try:
                end = start.replace(year=start.year + f['years']) - timedelta(days=1)
                result.update(illustrative_expiry=end.isoformat(), remaining_days_inclusive=(end - date.fromisoformat(f['as_of'])).days + 1)
                if end.isoformat() != f['stated_expiry'] or result['remaining_days_inclusive'] <= 0:
                    issues.append('Check term wording and expiry against the operative lease.')
            except (OverflowError, ValueError):
                issues.append('Check anniversary and calendar manually.')
        if code == 'LH05' and f['allocation_status'] != 'agreed':
            issues.append('Resolve disputed works allocation.')
        if code == 'LH06' and f['seller_pence'] + f['buyer_pence'] != f['total_pence']:
            issues.append('Reconcile apportionments independently of reserves.')
        if code == 'LH07' and not f['cover_start'] <= f['completion_date'] <= f['cover_end']:
            issues.append('Check cover at completion.')
        if code == 'LH10' and f['share_status'] not in ('original', 'replacement_issued'):
            issues.append('Check share replacement and membership separately.')
    if code == 'LH11':
        result['specialist_review_required'] = True
        if jurisdiction != 'England':
            issues.append('Obtain Welsh building safety review separately.')
        elif 'building_safety' in facts:
            data = facts['building_safety']
            if not isinstance(data, dict) or not set(data) <= {'notice', 'as_of', 'history'}:
                raise ValueError('Provide England notice or history data only')
            detail = result['building_safety'] = preflight(dict(data, jurisdiction=jurisdiction))
            for key in ('notice', 'history'):
                issues.extend(str(x) for x in detail.get(key, {}).get('issues', []))
    result['status'] = 'open' if issues else 'awaiting_review'
    return result


def intake(facts, jurisdiction):
    """Inventory one lease chain including superior titles, variations and pack gaps."""
    issues = []
    rows = facts.get('instruments')
    expected = facts.get('expected_instruments')
    if not valid('plan_units', expected):
        issues.append('Supply the independent register of leases and variations.')
        expected = []
    if not isinstance(rows, list) or not rows:
        issues.append('Obtain the current lease, plan and variation chain.')
        rows = []
    seen = {}
    for row in rows:
        if not isinstance(row, dict) or not text(row.get('id')) or row['id'] in seen:
            issues.append('Check missing or duplicate instrument identifier.')
            continue
        key = row['id']
        seen[key] = row
        if row.get('kind') not in ('lease', 'variation') or not valid('operative_start', row.get('date')):
            issues.append('Check instrument type and operative date for ' + key)
        for field in ('plan', 'landlord', 'tenant', 'extent', 'operative_clause'):
            if not text(row.get(field)):
                issues.append('Check ' + field + ' for ' + key)
    for key in sorted(set(expected) ^ seen.keys()):
        issues.append('Reconcile instrument ' + key + ' with the register.')
    if not any(row.get('kind') == 'lease' for row in seen.values()):
        issues.append('Identify the principal grant.')
    for key, row in seen.items():
        if row.get('kind') == 'variation':
            base = seen.get(row.get('lease')) if text(row.get('lease')) else None
            if not base or base.get('kind') != 'lease' or str(row.get('date')) < str(base.get('date')):
                issues.append('Verify the affected grant and chronology for ' + key)
    required = ('transfer_covenant management_party insurance term rent_review services arrears '
                'major_works reserve_fund apportionment building_safety_route').split()
    for key in required:
        if not text(facts.get(key)):
            issues.append('Obtain evidence or a reviewed exception for ' + key)
    if facts.get('building_safety_route') != jurisdiction:
        issues.append('Review building location and applicable evidence route.')
    if set(facts) - set(required) - {'instruments', 'expected_instruments'}:
        issues.append('Unexpected leasehold intake fields.')
    return dict(code='LHD', name='Leasehold intake', action='Trace all grants, variations and related checks.',
                stage='leasehold', findings=issues, status='open' if issues else 'awaiting_review',
                authorised=False, instruments=sorted(seen), required=required + ['instruments', 'expected_instruments'],
                follow_up=list(ROUTES))
