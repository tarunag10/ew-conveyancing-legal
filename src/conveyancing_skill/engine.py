"""No-network deterministic conveyancing quality gates and calculations.

The CLI does not perform legal sign-off, bank verification or source refresh.
"""
from __future__ import annotations
import json
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from .professional_eligibility import SOURCE_URLS, certificate_findings, identity_findings

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT/'knowledge').is_dir():
    ROOT=Path(__file__).resolve().parent/'data'

class LegalReviewRequired(ValueError):
    """Refuse to assume a fact, tax category, legal source or deadline."""


def load(rel: str):
    path=(ROOT / rel).resolve()
    if ROOT not in path.parents:
        raise LegalReviewRequired('Path must stay within repository')
    data = json.loads(path.read_text(encoding='utf8'))
    # Additive specialist registries; preserve every original record and order.
    supplements = {
        'knowledge/forms/catalogue.json': ('forms.json', 'code'),
        'knowledge/legislation/source-index.json': ('sources.json', 'id'),
        'knowledge/legislation/rules.json': ('rules.json', 'id'),
        'knowledge/workflows/profiles.json': ('profiles.json', 'id'),
    }
    if rel in supplements:
        filename, key = supplements[rel]
        extra = (ROOT / 'knowledge' / 'building-safety' / filename).resolve()
        if ROOT not in extra.parents or not extra.is_file():
            raise LegalReviewRequired(f'Missing building safety registry: {filename}')
        additions = json.loads(extra.read_text(encoding='utf8'))
        if not isinstance(data, list) or not isinstance(additions, list):
            raise LegalReviewRequired(f'Expected list registry: {rel}')
        keys = [row[key] for row in data + additions]
        if len(keys) != len(set(keys)):
            raise LegalReviewRequired(f'Duplicate registry keys: {rel}')
        data = data + additions
    return data


def money(value) -> Decimal:
    if isinstance(value, bool):
        raise LegalReviewRequired('Boolean is not a monetary amount')
    try:
        n = Decimal(str(value))
    except (InvalidOperation, ValueError) as e:
        raise LegalReviewRequired(f'Invalid monetary amount: {value!r}') from e
    if not n.is_finite():
        raise LegalReviewRequired('Non-finite amount is invalid')
    try:
        return n.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise LegalReviewRequired('Monetary amount exceeds supported precision') from exc


def fmt(v):
    return f'£{v:,.2f}'


def _cpse_lookup_records():
    register = load('skills/commercial-property-enquiries/references/PUBLISHER_REGISTER.json')
    for entry in register['forms']:
        code = entry['code']
        title = (f"Commercial Property Standard Enquiries {code.split('.')[-1]}"
                 if code.startswith('CPSE.') else entry['purpose'])
        yield {
            'code': code,
            'official_title': title,
            'issuer': register['publisher'],
            'category': 'Professional pre-contract enquiries',
            'jurisdiction': register['jurisdiction'],
            'purpose': entry['purpose'],
            'version': entry['version'],
            'publisher_listed_date': None,
            'publisher_date_last_checked': register['listing_checked_date'],
            'file_revision_verified': False,
            'official_catalogue_url': register['catalogue_url'],
            'official_form_page_url': entry.get('page'),
            'official_download_link': None,
            'official_pdf_download_link': None,
            'publisher_word_landing_page': entry.get('word_landing_page'),
            'publisher_pdf_landing_page': entry.get('pdf_landing_page'),
            'copyright': 'PROPRIETARY: reference only; obtain the authorised original; no redistribution.',
            'status': 'publisher_listing_only',
            'verification_status': register['verification_status'],
            'when_required': 'Check the actual transaction and operative instructions.',
            'section_guidance': register['policy'],
        }


def forms(query: str):
    q = query.casefold().strip()
    # Replace the historical CPSE catalogue rows in lookups without changing the base
    # reference registry used to validate versioned inventory counts.
    from .hmlr_form_catalogue import apply_verified_hmlr_sources
    rows = apply_verified_hmlr_sources(load('knowledge/forms/catalogue.json'),
                                       load('knowledge/forms/COMMON_HMLR_SOURCES.json'))
    base = (x for x in rows if not re.fullmatch(r'CPSE[ .-]?[1-7]', x['code'], re.IGNORECASE))
    cpse = list(_cpse_lookup_records())
    exact_cpse = re.fullmatch(r'cpse[ .-]*([1-7])', q)
    if exact_cpse:
        return [x for x in cpse if x['code'] == f'CPSE.{exact_cpse[1]}']
    return [x for x in [*base, *cpse]
            if q in x['code'].casefold() or q in x['official_title'].casefold()]


# Stage identity and all default review statuses remain controlled by the engine.
WORKFLOW_OVERRIDE_FIELDS = {
    'sequence', 'applies', 'mandatory_tasks', 'conditional_tasks', 'documents_required',
    'responsible_parties', 'dependencies', 'deadlines', 'professional_obligations',
    'risks', 'client_confirmation', 'lender_reporting', 'completion_criteria',
    'expected_outputs', 'review_prompts', 'escalation_triggers',
}


def workflow(profile: str):
    stages=load('knowledge/workflows/stages.json')
    matches=[x for x in load('knowledge/workflows/profiles.json') if x['id']==profile]
    if not matches:
        raise LegalReviewRequired(f'Unknown profile {profile}; use workflow --list')
    selected_profile = matches[0]
    overrides = selected_profile.get('stage_overrides', {})
    stage_ids = {stage['id'] for stage in stages}
    if not isinstance(overrides, dict) or (set(overrides) - stage_ids):
        raise LegalReviewRequired(f'Invalid or unknown stage override for workflow: {profile}')
    for stage in stages:
        if not isinstance(overrides.get(stage['id'], {}), dict):
            raise LegalReviewRequired(f"Invalid override for stage: {stage['id']}")
        for field, value in overrides.get(stage['id'], {}).items():
            if field not in WORKFLOW_OVERRIDE_FIELDS or field not in stage or type(value) is not type(stage[field]):
                raise LegalReviewRequired(f'Unsupported workflow override field or value: {field}')
            if field == 'dependencies' and any(not isinstance(dep, str) or dep not in stage_ids for dep in value):
                raise LegalReviewRequired(f"Unknown dependency for stage: {stage['id']}")
            stage[field] = value
        stage['work_record']={
            'status':'outstanding',
            'deliverables':[{'item':item,'status':'outstanding','evidence_refs':[],'notes':None} for item in stage['expected_outputs']],
            'evidence_reviewed':[],
            'findings':[],
            'open_actions':[{'action':task,'status':'outstanding','owner':None,'due_date':None} for task in stage['mandatory_tasks']],
            'conditional_review':[{'task':task,'applicability':'unassessed','rationale':None} for task in stage['conditional_tasks']],
            'completion_evidence':[],
            'client_instructions':[],
            'lender_reports':[],
            'human_review':{'reviewer':None,'decision':'pending','reviewed_at':None},
        }
    stages.sort(key=lambda stage: stage['sequence'])
    return {'profile': selected_profile, 'stages': stages, 'approval_state':'none; all evidence gates remain outstanding'}


def tax_estimate(jurisdiction: str, price, as_of: str, additional=False, *, acknowledge_simple=False, complexity_flags=()):
    """Constrained illustrative snapshot calculation; freshness dates warn, not block."""
    if not acknowledge_simple:
        raise LegalReviewRequired('Must explicitly acknowledge this is a simple residential illustrative case')
    if complexity_flags:
        raise LegalReviewRequired('Complex tax issue requires specialist review: '+', '.join(complexity_flags))
    data=load('knowledge/legislation/tax-rates.json')
    d=date.fromisoformat(as_of)
    review_reminder=data.get('review_reminder_date')
    verified_date=data.get('last_verified_date')
    verification_notes=[]
    if not verified_date:
        verification_notes.append('No snapshot verification date is recorded; confirm current rates with the official authority.')
    elif d>date.fromisoformat(verified_date):
        verification_notes.append(f'Requested date is after the snapshot check on {verified_date}; confirm current rates with the official authority.')
    if not review_reminder:
        verification_notes.append('No snapshot review reminder date is recorded; confirm current rates with the official authority.')
    elif d>date.fromisoformat(review_reminder):
        verification_notes.append(f'Snapshot review reminder date {review_reminder} has passed; confirm current rates with the official authority.')
    if review_reminder and date.today()>date.fromisoformat(review_reminder) and d<=date.fromisoformat(review_reminder):
        verification_notes.append(f'Snapshot review reminder {review_reminder} is overdue as at the calculation date {date.today()}; requested historical date does not establish source freshness.')
    rate = next((r for r in data['regimes'] if r['jurisdiction']==jurisdiction.lower() and r['additional']==additional),None)
    if rate is None: raise LegalReviewRequired('Unknown jurisdiction/regime')
    if d<date.fromisoformat(rate['effective_from']):
        verification_notes.append(f'Requested date predates the available rate schedule effective {rate["effective_from"]}; this illustration may not represent tax due. Check the historical schedule.')
    verification_notes.append('Check effective date, contract exchange and transitional provisions, eligibility, chargeable consideration, reliefs and the applicable official schedule; bands alone do not establish liability.')
    if type(additional) is not bool:
        raise LegalReviewRequired('Additional-property arithmetic selector must be an explicit boolean')
    if additional:
        verification_notes.append('Higher-rate eligibility and any relevant transaction threshold must be checked separately; the selected flag does not establish that higher rates apply.')
    value=money(price)
    if value < 0: raise LegalReviewRequired('Purchase price must not be negative')
    tax=Decimal('0'); lower=Decimal('0'); breakdown=[]
    for band in rate['bands']:
        upper=Decimal(band['limit']) if band['limit'] else value
        taxable=max(Decimal(0),min(value,upper)-lower)
        portion=(taxable*Decimal(band['rate'])).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
        breakdown.append({'from':str(lower),'to':str(upper) if band['limit'] else 'above', 'taxed':str(taxable),'rate':band['rate'],'duty':str(portion)})
        tax+=portion
        if value<=upper: break
        lower=upper
    verification_status='live_confirmation_required' if verification_notes else 'dated_snapshot'
    verification_note=' '.join(verification_notes) if verification_notes else f'Snapshot last checked {verified_date}; confirm rates for the actual effective date.'
    return {'jurisdiction':jurisdiction,'regime':rate['id'],'price':str(value),'tax':str(tax),'breakdown':breakdown,'source_url':rate['source'],'snapshot_verified':verified_date,'verification_status':verification_status,'verification_note':verification_note,'effective_from':rate['effective_from'],'review_reminder_date':review_reminder,'eligibility_status':'NOT ASSESSED; manual arithmetic selector only. Use sdlt workflow for joint purchasers.', 'legal_status':'ILLUSTRATIVE ONLY; '+verification_note+' Validate reliefs, surcharges, chargeable consideration and rates at actual effective date.'}


def statutory_deadline(event: str, on: str, holidays=None):
    start=date.fromisoformat(on)
    e=event.lower()
    if e in ('sdlt','hmrc-sdlt'): days=14;typ='calendar'
    elif e in ('ltt','wra-ltt'): days=30;typ='calendar'
    elif e in ('mr01','company-charge'): days=21;typ='calendar'
    elif e in ('priority','os1','os2'):days=30;typ='working'
    else: raise LegalReviewRequired('Unknown deadline rule; contractual deadlines must be independently supplied and construed')
    if typ=='calendar':
        due=start+timedelta(days=days)
        comment='Unadjusted legal period; effective/creation date and service must be confirmed. Payment banking cutoff may precede this date.'
    else:
        if holidays is None:
            raise LegalReviewRequired('Priority calculation needs explicit public-holiday calendar and actual application RECEIPT date; no inferred holidays')
        hs={date.fromisoformat(x) for x in holidays};due=start;n=0
        while n<days:
            due+=timedelta(days=1)
            if due.weekday()<5 and due not in hs: n+=1
        comment='Provisional expiry by HMLR PG12 section 5.2: midnight end of 30th working day after receipt. Deliver the protected application by noon on the expiry date to ensure day-list entry in time; it must ultimately complete by registration. Check the actual search certificate, day-list rules, holidays and any extension for interruption of services.'
    return {'type':e,'event_date':str(start),'due_date':str(due),'period_days':days,'day_type':typ,'warning':comment,'legal_status':'PROVISIONAL CALCULATION; confirm current rule and triggering event','delivery_by_noon_date':str(due) if typ=='working' else None}


def completion(statement:dict):
    """Buyer-side reconciliation. All amounts are input figures, NOT verified bank balances."""
    if not isinstance(statement,dict):
        raise LegalReviewRequired('Completion input must be an object')
    for key in ('seller_debits','seller_credits','other_payments'):
        rows=statement.get(key,[])
        if not isinstance(rows,list) or any(not isinstance(row,dict) or 'amount' not in row for row in rows):
            raise LegalReviewRequired(f'{key}: provide a list of items with monetary amounts')
    if statement.get('side')!='buyer':
        raise LegalReviewRequired('This deterministic statement currently supports buyer-side only')
    needed=['purchase_price','deposit_paid','cleared_client_funds','cleared_lender_funds']
    missing=[k for k in needed if k not in statement]
    if missing: raise LegalReviewRequired('Missing monetary inputs: '+', '.join(missing))
    price=money(statement['purchase_price']);deposit=money(statement['deposit_paid'])
    if price<0 or deposit<0 or deposit>price:raise LegalReviewRequired('Invalid purchase or deposit amounts')
    seller_debits = sum((money(x['amount']) for x in statement.get('seller_debits',[])),Decimal(0))
    seller_credits = sum((money(x['amount']) for x in statement.get('seller_credits',[])),Decimal(0))
    other = sum((money(x['amount']) for x in statement.get('other_payments',[])),Decimal(0))
    if any(money(x['amount'])<0 for k in ('seller_debits','seller_credits','other_payments') for x in statement.get(k,[])):
        raise LegalReviewRequired('Item amounts must be nonnegative: use appropriate debit/credit category')
    due_seller=price-deposit+seller_debits-seller_credits
    if due_seller<0: raise LegalReviewRequired('Negative seller completion sum: verify apportionments')
    spending=due_seller+other
    cleared=money(statement['cleared_client_funds'])+money(statement['cleared_lender_funds'])
    if min(money(statement['cleared_client_funds']),money(statement['cleared_lender_funds']))<0:
        raise LegalReviewRequired('Funds cannot be negative')
    gap=(cleared-spending).quantize(Decimal('0.01'))
    blockers=[]
    if gap<0: blockers.append('Funds shortfall based on input amounts')
    if statement.get('bank_evidence_confirmed_by_human') is not True:blockers.append('Actual bank cleared funds not independently confirmed by authorised user')
    if statement.get('lender_conditions_satisfied_by_human') is not True:blockers.append('Lender conditions not confirmed by authorised user')
    return {'purchase_price':str(price),'deposit_credit':str(deposit),'seller_debits':str(seller_debits),'seller_credits':str(seller_credits),'balance_due_to_seller':str(due_seller),'other_payments':str(other),'total_required_at_completion':str(spending),'input_cleared_funds':str(cleared),'surplus_or_shortfall':str(gap),'completion_blockers':blockers,'ready_to_send_funds':False,'disclaimer':'No bank feed, lender authority or actual payment verified. Human-only completion release.'}

# Detect issues from structured, explicit case assertions: never claim to have parsed an unsupplied deed.
def review_matter(m:dict):
    validate_observations(m)
    issues=[]
    def add(code,levels,fact,missing,action,source=None,blocker=False,document_id=None,locator=None,requirement_ref=None):
        issue={'code':code,'risk_levels':levels,'recorded_fact':fact,'missing_evidence':missing,'next_action':action,'evidence_ref':source or 'No satisfactory primary evidence supplied','completion_blocker':blocker}
        if document_id or locator:
            issue['evidence_location']={'document_id':document_id,'locator':locator}
        if requirement_ref:
            issue['requirement_source_ref']=requirement_ref
        issues.append(issue)
    docs=m.get('documents',[])
    titles={d.get('title_number') for d in docs if d.get('title_number')}
    addresses={re.sub(r'\s+',' ',d.get('property_address','').strip()).lower() for d in docs if d.get('property_address')}
    if len(titles)>1 and not m.get('multiple_titles_explained'):
        add('TITLE_NUMBER_CONFLICT',['R1','R3'],'Document metadata names different title numbers','Identify exact interests held and being transferred','Compare official registers and related titles',blocker=True)
    if len(addresses)>1:
        add('ADDRESS_CONFLICT',['R1'],'Document metadata contains different property descriptions','Check land extent and whether one address is historic','Require rectification or satisfactory documentary explanation',blocker=False)
    for c in m.get('charges',[]):
        state=c.get('status','unknown').lower()
        evidence=c.get('evidence_type','').lower()
        if state in ('vacated','discharged','redeemed','released') and (evidence not in ('registered_discharge','executed_release','accepted_e-ds1','accepted_eds1','official_register_updated','acceptable_endorsed_receipt') or not c.get('evidence_ref')):
            add('UNPROVEN_CHARGE_DISCHARGE',['R2','R3','R4'],f'Claimed {state} for charge {c.get("id","unknown")}','Satisfactory executed/recorded discharge and full scope of release','Obtain discharge evidence and verify registration / lender acceptance',c.get('evidence_ref'),blocker=True,document_id=c.get('evidence_document_id'),locator=c.get('evidence_locator'))
        elif state not in ('vacated','discharged','redeemed','released'):
            add('OUTSTANDING_CHARGE',['R2','R3','R4'],f'Charge {c.get("id","unknown")} not proven discharged','Redemption and release mechanism','Seek documentary release and assess lender priority',c.get('evidence_ref'),blocker=True,document_id=c.get('evidence_document_id'),locator=c.get('evidence_locator'))
    from .building_society_execution import screen_execution
    for index, record in enumerate(m.get('building_society_executions', []), 1):
        screened = screen_execution(**{key: record.get(key) for key in (
            'execution_date', 'method', 'signatories', 'witnessed', 'attested',
            'expressed', 'delivery', 'application_date', 'form')})
        for message in screened['findings']:
            add('BUILDING_SOCIETY_EXECUTION_REVIEW', ['R2', 'R3', 'R4'],
                f'Building society record {index}: {message}',
                'Original instrument, capacity, authority, execution and delivery evidence',
                'Review the applicable route and evidence with a qualified practitioner',
                record.get('evidence_ref'), blocker=True,
                document_id=record.get('evidence_document_id'), locator=record.get('evidence_locator'))
            issues[-1].update({k: screened[k] for k in ('execution_date', 'application_date', 'form', 'method')})
            issues[-1]['record_index'] = index
            issues[-1]['authority_url'] = (
                'https://www.gov.uk/government/publications/discharge-of-charges-pg31/practice-guide-31-discharges-of-charges'
                if screened['form'] in ('DS1', 'DS3') or 'PG31' in message else
                'https://www.gov.uk/government/publications/execution-of-deeds/practice-guide-8-execution-of-deeds'
            )
    for code, message, source in identity_findings(m.get('identity_verifications', [])):
        add(code, ['R2','R4'], message, 'Professional status and identity evidence', 'Review identity route and professional evidence with practitioner', blocker=True)
        issues[-1]['authority_url'] = SOURCE_URLS[source]
    for index, r in enumerate(m.get('restrictions',[]), 1):
        for code, message, source in certificate_findings(r):
            add(f'REG-CERT-{index}-{code}', ['R2','R4'], message, 'Certificate and professional authority evidence',
                'Review actual certificate and professional authority with practitioner', r.get('evidence_ref'),
                blocker=True, document_id=r.get('evidence_document_id'), locator=r.get('evidence_locator'))
            issues[-1]['authority_url'] = SOURCE_URLS[source]
        if r.get('required') and (r.get('status') not in ('verified','authorised_waiver') or not r.get('evidence_ref') or r.get('checked_by_human') is not True):
            add('UNSATISFIED_RESTRICTION',['R2','R4'],r.get('wording','Restriction recorded'),'Correct certificate/consent or registrar-acceptable removal','Request evidence satisfying the exact restriction',r.get('evidence_ref'),blocker=True,document_id=r.get('evidence_document_id'),locator=r.get('evidence_locator'))
    access=m.get('access',{})
    if access.get('public_highway_claimed') and not (access.get('official_highways_confirmation') is True and access.get('evidence_ref') and access.get('checked_by_human') is True):
        add('HIGHWAY_STATUS_UNVERIFIED',['R1','R3'],'Property stated to abut or have access to a public highway','Highway authority confirmation and legal access route','Verify adoption/public highway extent and deed rights',access.get('evidence_ref'),blocker=bool(access.get('critical_to_lender',False)),document_id=access.get('evidence_document_id'),locator=access.get('evidence_locator'))
    for x in m.get('lender_requirements',[]):
        if (x.get('status') not in ('verified','waived_by_lender','not_applicable') or not x.get('source_ref') or not x.get('evidence_ref') or x.get('checked_by_human') is not True):
            add('LENDER_CONDITION_OPEN',['R3','R4'] if x.get('blocking') else ['R1','R3'],f'Lender requirement {x.get("id","unknown")}: {x.get("text","not transcribed")}','Evidence or written lender waiver','Obtain and verify precisely required document/approval',x.get('evidence_ref'),blocker=bool(x.get('blocking')),document_id=x.get('evidence_document_id'),locator=x.get('evidence_locator'),requirement_ref=x.get('source_ref'))
    if m.get('building_safety',{}).get('potentially_applicable') and not m.get('building_safety',{}).get('documented_assessment'):
        add('BUILDING_SAFETY_UNASSESSED',['R2','R3'],'Building Safety Act protections may apply (not yet evidenced)','Building and lease status, landlord/leaseholder certificates as applicable','Evaluate England-specific rules and lender evidence',blocker=True)
    for req in m.get('missing_documents',[]):
        add('MISSING_DOCUMENT',['R1'],f'Missing: {req}','Required document','Obtain and assess before sign-off')
    doc_register=[{'document_id':d.get('document_id'),'document_type':d.get('document_type')} for d in docs]
    return {'matter_id':m.get('matter_id','UNSPECIFIED'),'jurisdiction':m.get('jurisdiction','UNKNOWN'),'transaction_type':m.get('transaction_type'),'observed_document_count':len(docs),'document_register':doc_register,'issues':issues,'completion_blockers':[i['code'] for i in issues if i['completion_blocker']],'completion_readiness':'NOT ASSESSED / NO AUTOMATED SIGN-OFF','notices':['Findings use only structured facts provided to the CLI; no underlying signatures or legal instruments authenticated.','Evidence locations are user-entered references, not verified citations; check every reference against the original.','Underlying lender and statutory source instructions need current use-point verification.']}


def validate_observations(value, schema=None, path='matter'):
    """Validate supplied fields against the bundled observation schema.

    Partial observations remain permitted; omitted evidence never implies approval.
    This is deliberately a shape check, not full JSON Schema validation.
    """
    if schema is None:schema=load('schemas/matter.schema.json')
    kind=schema.get('type')
    valid={'object':isinstance(value,dict),'array':isinstance(value,list),
           'string':isinstance(value,str),'boolean':type(value) is bool}
    if kind in valid and not valid[kind]:
        raise LegalReviewRequired(f'{path}: expected {kind}')
    if schema.get('format') == 'date':
        from .building_society_execution import calendar_date
        if calendar_date(value) is None:
            raise LegalReviewRequired(f'{path}: expected a valid YYYY-MM-DD date')
    if 'enum' in schema and value not in schema['enum']:
        raise LegalReviewRequired(f'{path}: unsupported value')
    if kind=='object':
        for key,child in schema.get('properties',{}).items():
            if key in value:validate_observations(value[key],child,f'{path}.{key}')
    elif kind=='array':
        for index,child in enumerate(value):validate_observations(child,schema.get('items',{}),f'{path}[{index}]')

