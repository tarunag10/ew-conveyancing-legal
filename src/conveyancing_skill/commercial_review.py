"""Structured commercial reconciliation for private review. No legal effect or external actions."""
from .commercial_tax import assess, iso, money


def present(v):
    return isinstance(v, str) and v.isprintable() and v == v.strip() and v.casefold() not in (
        '', '-', '?', 'missing', 'unknown', 'unverified', 'pending', 'tbc', 'n/a', 'disputed')


def valid(key, value):
    if key.endswith('_pence'):
        return money(value)
    if key.endswith('_date'):
        return iso(value)
    if key.endswith('_ids'):
        return isinstance(value, list) and bool(value) and all(map(present, value)) and len(set(value)) == len(value)
    return present(value)


# Rule operators compare structured observations, never instructions embedded in a source.
RULES = {
    'CA01': 'lease_rent_pence=roll_rent_pence',
    'CA02': 'listed_letter=supplied_letter',
    'CA03': 'occupied_unit=classified_unit allocation_basis',
    'CA04': 'contract_ids=portfolio_ids completion_rule dependencies',
    'CA05': 'sale_rent_pence=lease_rent_pence sale_date=lease_date sale_conditions=lease_conditions sale_vat=lease_vat',
    'CA06': 'asset_owner=inventory_owner valuation_basis warranties_owner employment_owner services_owner',
    'CA07': 'condition_ref=planning_decision_ref trigger_date',
    'CA08': 'site=option_site option_record',
    'CA09': 'occupation:continuous tax_adviser',
    'CA10': 'fixtures_pence=allocated_pence specialist_instructions',
    'CA11': 'survey_extent=building_extent asbestos_record',
    'CA12': 'rates_pence=allocation_pence billing_record',
    'CA13': 'completion_date<=expiry_date certificate_site=site',
    'CA14': 'contamination:assessed environment_report',
    'CA15': 'deposit_pence=transferred_pence deposit_deed',
    'DV01': 'retained_access=reserved_access services_plan',
    'DV02': 'trigger_ref=exercise_ref minimum_pence<=consideration_pence',
    'DV03': 'waterfall_pence=worked_fee_pence promotion_costs_pence',
    'DV04': 'overage_security=release_record trigger notice_date',
    'DV05': 'condition=discharged_condition',
    'DV06': 'contribution_pence=paid_pence obligation_ref',
    'DV07': 'adoption_ref=bond_ref roads drainage',
    'DV08': 'liable_party=assumption_party liability_notice',
    'DV09': 'claimed_start_date=occupation_date regime_review',
    'DV10': 'equipment_plan=wayleave_plan',
    'CL01': 'heads_repair=lease_repair signed_condition_schedule',
    'CL02': 'required_access_ids=granted_access_ids',
    'CL03': 'intended_use=permitted_use',
    'CL04': 'loading_area=plan_area',
    'CL05': 'fit_out_ref=licence_ref',
    'CL06': 'intended_hours=permitted_hours',
    'CL07': 'works_scope=completion_scope',
    'CL08': 'exclusive_possession:absent classification_review',
    'CL09': 'required_guarantee=replacement_guarantee release_ref',
    'CL10': 'underlease_end_date<superior_end_date',
    'CL11': 'works_ref=reinstatement_ref',
    'CL12': 'original_extent=varied_extent',
    'CL13': 'interest_ids=consent_ids',
    'CL14': 'proposed_end_date<intermediate_end_date',
    'CL15': 'ground_ids=evidenced_ground_ids',
    'CL16': 'warning_date<declaration_date declaration_date<binding_date procedure_review',
    'CL17': 'index_date=clause_date',
    'CL18': 'service_address=clause_address notice_clause method preconditions:reviewed service_date arrears_pence subsequent_acts',
    'CL19': 'work_ids condition_schedule mitigation',
    'CL20': 'trust_owner=deed_owner',
}

LABELS = {
    'CA01': ('Shop investment', 'rent roll overstated', 'match signed leases'),
    'CA02': ('Office disposal', 'tenant side letter missing', 'obtain disclosure'),
    'CA03': ('Mixed-use', 'flat occupied informally', 'classify each unit'),
    'CA04': ('Portfolio', 'one title absent from contract', 'reconcile bundle'),
    'CA05': ('Sale and leaseback', 'rent differs between documents', 'agree linked terms'),
    'CA06': ('Trading business', 'equipment ownership disputed', 'separate assets'),
    'CA07': ('Conditional sale', 'trigger evidence missing', 'verify planning decision'),
    'CA08': ('VAT', 'option evidence identifies other site', 'obtain property-specific record'),
    'CA09': ('Going concern', 'occupation interrupted', 'refer tax treatment'),
    'CA10': ('Capital allowances', 'fixtures allocation missing', 'confirm specialist instructions'),
    'CA11': ('Warehouse', 'asbestos records incomplete', 'seek survey'),
    'CA12': ('Retail park', 'business rate allocation unclear', 'request bills'),
    'CA13': ('Energy', 'certificate expired', 'verify exemption or replacement'),
    'CA14': ('Former factory', 'contamination risk', 'recommend specialist report'),
    'CA15': ('Tenanted sale', 'deposit unaccounted for', 'trace transfer terms'),
    'CL01': ('Whole lease', 'repair scope exceeds terms', 'obtain signed condition schedule'),
    'CL02': ('Part lease', 'shared staircase omitted', 'resolve access rights'),
    'CL03': ('Restaurant', 'planning use mismatch', 'verify permissions'),
    'CL04': ('Industrial', 'loading area omitted', 'check plan'),
    'CL05': ('Medical', 'fit-out obligations uncertain', 'agree consents'),
    'CL06': ('Hospitality', 'opening restrictions conflict', 'reconcile use'),
    'CL07': ('Agreement for lease', 'works condition outstanding', 'obtain completion evidence'),
    'CL08': ('Short occupation', 'exclusive possession indicators', 'escalate classification'),
    'CL09': ('Assignment', 'guarantor coverage changes', 'review release and replacement'),
    'CL10': ('Underlease', 'superior term expires first', 'correct term'),
    'CL11': ('Alterations', 'reinstatement obligation unclear', 'settle wording'),
    'CL12': ('Variation', 'extent increased', 'review surrender and regrant'),
    'CL13': ('Surrender', 'third-party interests remain', 'obtain relevant consents'),
    'CL14': ('Protected renewal', 'intermediate landlord term short', 'trace competent landlord'),
    'CL15': ('Opposed renewal', 'grounds not evidenced', 'refer dispute'),
    'CL16': ('Contracting out', 'declaration chronology inconsistent', 'check procedure'),
    'CL17': ('Rent review', 'index date wrong', 'correct formula inputs'),
    'CL18': ('Break', 'service address obsolete', 'verify effective address'),
    'CL19': ('Dilapidations', 'works duplicated', 'reconcile schedule'),
    'CL20': ('Deposit', 'trust terms conflict with ownership deed', 'change drafting route'),
    'DV01': ('Plot transfer', 'retained land access omitted', 'agree reservation'),
    'DV02': ('Option', 'trigger letter missing', 'verify exercise evidence'),
    'DV03': ('Promotion', 'fee waterfall disputed', 'compare worked calculation'),
    'DV04': ('Overage', 'release unrecorded', 'track restriction'),
    'DV05': ('Planning', 'condition undischarged', 'obtain decision'),
    'DV06': ('Section 106', 'contribution unpaid', 'verify obligation'),
    'DV07': ('Infrastructure', 'adoption bond missing', 'inspect agreement'),
    'DV08': ('CIL', 'liability assumption uncertain', 'obtain notices'),
    'DV09': ('Agricultural tenancy', 'occupation start disputed', 'identify regime'),
    'DV10': ('Wayleave', 'equipment outside plan', 'seek revised route'),
}


def check_rule(rule, facts):
    for op in ('<=', '<', '=', ':'):
        if op in rule:
            a, b = rule.split(op)
            x, y = facts.get(a), facts.get(b)
            if not valid(a, x):
                return False
            if op == ':':
                return x == b
            if not valid(b, y):
                return False
            if op == '=':
                return set(x) == set(y) if a.endswith('_ids') else x == y
            return x <= y if op == '<=' else x < y
    return valid(rule, facts.get(rule))


UNIT = ('title extent tenant term rent_pence review_date concessions side_letters deposit_pence '
        'arrears_pence guarantees insurance service_charge_pence options breaks occupation').split()
SCHEDULES = {
    'schedule': UNIT, 'leases': UNIT,
    'accounts': ['rent_pence', 'deposit_pence', 'arrears_pence', 'service_charge_pence'],
    'inspection': ['occupation', 'extent', 'tenant'],
    'cpse': ['occupation', 'tenant', 'side_letters', 'title', 'question', 'answer', 'evidence', 'status'],
}


def reconcile(f, issues):
    indexed = {}
    for name, keys in SCHEDULES.items():
        rows = f.get(name)
        index = indexed[name] = {}
        if not isinstance(rows, list) or not rows:
            issues.append('Supply ' + name + ' unit schedule')
            continue
        for row in rows:
            if not isinstance(row, dict) or not present(row.get('unit')) or row['unit'] in index:
                issues.append('Missing or duplicate unit in ' + name)
                continue
            unit = row['unit']
            index[unit] = row
            for key in keys:
                if not valid(key, row.get(key)):
                    issues.append(f'{unit}: check {name} {key}')
            if name == 'cpse' and row.get('status') != 'answered':
                issues.append(f'{unit}: follow up CPSE response')
    matrix = {}
    candidates = {'CPSE.1'}
    for unit in sorted(set().union(*indexed.values())):
        rows = matrix[unit] = {name: index.get(unit) for name, index in indexed.items()}
        for name, row in rows.items():
            if row is None:
                issues.append(f'{unit}: missing from {name}')
                continue
            if row.get('occupation') == 'commercial':
                candidates.add('CPSE.2')
            elif row.get('occupation') == 'residential':
                candidates.add('CPSE.6')
            elif 'occupation' in row and row['occupation'] != 'vacant':
                issues.append(f'{unit}: classify occupation in {name}')
            if rows['schedule'] and name != 'schedule':
                for key in SCHEDULES[name]:
                    if key in UNIT and row.get(key) != rows['schedule'].get(key):
                        issues.append(f'{unit}: {name} conflicts with schedule on {key}')
    return dict(units=matrix, cpse_candidates=sorted(candidates))


TERMS = 'plan term_end_date rent_pence repair insurance alienation guarantee security landlord tenant'.split()


def leases(code, f, issues):
    heads, draft = f.get('heads'), f.get('draft')
    if not isinstance(heads, dict) or not isinstance(draft, dict):
        issues.append('Supply heads of terms and draft')
        return {}
    for key in TERMS:
        if not valid(key, heads.get(key)) or heads.get(key) != draft.get(key) or not valid(key, draft.get(key)):
            issues.append('Resolve draft ' + key)
    if code in ('CL14', 'CL15'):
        old = f.get('existing')
        if not isinstance(old, dict) or not all(valid(k, old.get(k)) for k in TERMS):
            issues.append('Obtain existing lease terms for renewal comparison')
        else:
            changes = sorted(k for k in TERMS if old[k] != draft.get(k))
            if changes != f.get('reviewed_changes'):
                issues.append('Review each changed term against the existing lease')
        if heads.get('security') != 'protected':
            issues.append('Review renewal protection and continuation')
        if code == 'CL14' and f.get('proposed_end_date') != draft.get('term_end_date'):
            issues.append('Reconcile proposed end date with renewal draft')
    if code == 'CL16' and draft.get('security') != 'excluded':
        issues.append('Contracting-out instructions conflict with proposed security')
    if code == 'CL10' and f.get('underlease_end_date') != draft.get('term_end_date'):
        issues.append('Reconcile underlease term with the draft')
    hierarchy = f.get('hierarchy')
    if not isinstance(hierarchy, list) or not hierarchy or not all(isinstance(r, dict) for r in hierarchy):
        issues.append('Supply landlord hierarchy')
        return {}
    owners = set()
    for i, row in enumerate(hierarchy):
        owner = row.get('owner')
        if not present(owner) or owner in owners or owner == draft.get('tenant'):
            issues.append('Check hierarchy identity')
            continue
        owners.add(owner)
        if not present(row.get('title')) or row.get('plan') != draft.get('plan'):
            issues.append('Check superior title or plan')
        if i:
            if row.get('grantor') != hierarchy[i-1].get('owner'):
                issues.append('Broken superior chain')
            end = row.get('end_date')
            prior = hierarchy[i-1].get('end_date')
            proposed = draft.get('term_end_date')
            if (not iso(end) or not iso(proposed) or end <= proposed
                    or (i > 1 and (not iso(prior) or prior <= end))):
                issues.append('Review superior term and competent landlord')
        if row.get('consent') not in ('granted', 'not_required') or not present(row.get('consent_basis')):
            issues.append('Confirm superior consent independently of request')
    if code in ('CL10', 'CL14'):
        term_key = 'superior_end_date' if code == 'CL10' else 'intermediate_end_date'
        if len(hierarchy) < 2 or hierarchy[-1].get('end_date') != f.get(term_key):
            issues.append('Trace the actual intermediate term in the hierarchy')
    if hierarchy[-1].get('owner') != draft.get('landlord'):
        issues.append('Wrong immediate landlord')
    if f.get('common_director') is not False:
        issues.append('Separate authority and conflict review')
    if heads.get('security') not in ('protected', 'excluded', 'referred') or heads.get('security') == 'referred':
        issues.append('Review security of tenure')
    for key in ('occupation_history', 'protection_basis', 'authority_record', 'decision_record'):
        if not present(f.get(key)):
            issues.append('Verify ' + key)
    if f.get('recipient') != f.get('competent_landlord') or f.get('competent_landlord') not in [
            r.get('owner') for r in hierarchy]:
        issues.append('Check competent landlord and notice recipient')
    return dict(hierarchy=hierarchy, heads=heads, draft=draft, recipient=f.get('recipient'))


def review(code, facts, jurisdiction):
    if not isinstance(code, str) or code not in (*RULES, 'TAX') or not isinstance(facts, dict):
        raise ValueError('Expected a commercial review code and factual object')
    issues = []
    if code == 'TAX':
        name, action, stage = 'Commercial tax', 'Verify the effective rates and tax treatment', 'tax'
        details = assess(facts, jurisdiction, issues)
    else:
        if jurisdiction not in ('England', 'Wales'):
            issues.append('Confirm property jurisdiction')
        name, problem, action = LABELS[code]
        stage = {'DV': 'title', 'CL': 'leasehold', 'CA': 'contract'}[code[:2]]
        if code.startswith('CA'):
            details = reconcile(facts, issues)
            if facts.get('vat') not in ('reviewed_chargeable', 'reviewed_exempt', 'reviewed_outside_scope') or not present(facts.get('vat_evidence')):
                issues.append('Refer VAT treatment and obtain evidence')
        elif code.startswith('CL'):
            details = leases(code, facts, issues)
        else:
            details = {}
            for key in ('authority', 'evidence_date', 'title_plan', 'mapped_land', 'services', 'access'):
                if not valid(key, facts.get(key)):
                    issues.append('Verify ' + key)
            if facts.get('title_plan') != facts.get('mapped_land') or facts.get('open_conditions') != []:
                issues.append('Unmapped land or outstanding development conditions')
        for rule in RULES[code].split():
            if not check_rule(rule, facts):
                issues.append(problem + ', check ' + rule)
    return dict(code=code, stage=stage, action=action, name=name, findings=issues, details=details,
                authorised=False, status='open' if issues else 'awaiting_review')
