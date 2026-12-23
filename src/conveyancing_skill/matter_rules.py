"""Conveyancing workbench: evidence-driven conditional checks, NOT legal certification.
All findings are triage, not lender approval or legal opinion. No external actions.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from .matter_store import MatterError, validate_matter
from .matter_intelligence import contradictions, normalize
from .professional_eligibility import certificate_findings, identity_findings

SOURCE_DATE = '2026-11-20'
AUTHORITIES = {
    'hmrc_sdlt':{'url':'https://www.gov.uk/guidance/check-if-you-need-to-send-a-stamp-duty-land-tax-return','checked':'2026-11-20'},
    'wra_ltt':{'url':'https://www.legislation.gov.uk/anaw/2017/1/section/44','checked':'2026-11-20'},
    'wra_ltt_payment':{'url':'https://www.gov.wales/pay-land-transaction-tax','checked':'2026-11-20'},
    'hmlr_pg12':{'url':'https://www.gov.uk/government/publications/official-searches-and-outline-applications/practice-guide-12-official-searches-and-outline-applications','checked':'2026-11-20'},
    'companies_house_mr01':{'url':'https://www.gov.uk/guidance/register-a-charge-mortgage-for-a-limited-company','checked':'2026-11-20'},
    'hmlr_requisitions':{'url':'https://www.gov.uk/guidance/hm-land-registry-requisitions','checked':'2026-11-20'},
    'hmlr_pg50':{'url':'https://www.gov.uk/government/publications/requisition-and-cancellation-procedures/practice-guide-50-requisition-and-cancellation-procedures','checked':'2026-11-20'},
    'hmlr_drs':{'url':'https://www.gov.uk/government/publications/digital-registration-service','checked':'2026-11-20'},
    'hmlr_execution':{'url':'https://www.gov.uk/government/publications/execution-of-deeds','checked':'2026-11-20'},
    'hmlr_pg67':{'url':'https://www.gov.uk/government/publications/evidence-of-identity-conveyancers/practice-guide-67-evidence-of-identity-conveyancers','checked':'2026-12-15'},
    'hmlr_pg19':{'url':'https://www.gov.uk/government/publications/notices-restrictions-and-protection-of-third-party-interests-pg19/practice-guide-19-notices-restrictions-and-the-protection-of-third-party-interests-in-the-register','checked':'2026-12-15'},
    'hmlr_pg8':{'url':'https://www.gov.uk/government/publications/execution-of-deeds/practice-guide-8-execution-of-deeds','checked':'2026-12-09'},
    'hmlr_pg82':{'url':'https://www.gov.uk/government/publications/electronic-signatures-accepted-by-hm-land-registry-pg82/practice-guide-82-electronic-signatures-accepted-by-hm-land-registry','checked':'2026-12-09'},
    'hmlr_pg85':{'url':'https://www.gov.uk/government/publications/dispositionary-documents-and-qualified-electronic-signatures-pg85/practice-guide-85-dispositionary-documents-and-qualified-electronic-signatures','checked':'2026-12-09'},
    'hmlr_notice1':{'url':'https://www.gov.uk/government/publications/notices-under-the-land-registration-rules-2003/notice-1-hm-land-registry-network-services-creation-and-registration-of-digital-mortgages','checked':'2026-12-09'},
    'hmlr_notice2':{'url':'https://www.gov.uk/government/publications/notices-under-the-land-registration-rules-2003/notice-2-under-rule-54c-of-the-land-registration-rules-2003-documents-in-electronic-form-purporting-to-effect-registrable-dispositions','checked':'2026-12-09'},
    'sra_ai':{'url':'https://www.sra.org.uk/solicitors/guidance/misuse-ai/','checked':'2026-11-20'},
    'uk_finance':{'url':'https://lendershandbook.ukfinance.org.uk/','checked':'2026-11-20'}
}

RISK = {'info':0,'low':1,'medium':2,'high':3,'critical':4}

def issue(code:str, title:str, severity:str='medium', evidence: list|None=None, action:str='', owner:str|None=None, source:str|None=None)->dict:
    if severity not in RISK:raise MatterError('Unknown severity')
    return {'id':code,'title':title,'severity':severity,'evidence_refs':evidence or [],'suggested_action':action,'owner':owner,
            'status':'outstanding','authority':AUTHORITIES[source]['checked'] if source in AUTHORITIES else None,'authority_url':AUTHORITIES[source]['url'] if source in AUTHORITIES else None,
            'human_decision':'pending'}

def as_date(value:str|None, label:str='date')->date|None:
    if not value:return None
    try:return date.fromisoformat(value)
    except (TypeError,ValueError) as e:raise MatterError(f'{label} must be YYYY-MM-DD') from e

def days_before(d:date,n:int,kind:str,holidays:list[str]|None)->date|None:
    if kind in ('working_days','business_days'):
        if holidays is None:return None
        h={as_date(x,'bank holiday') for x in holidays};count=0
        while count<n:
            d-=timedelta(days=1)
            if d.weekday()<5 and d not in h:count+=1
        return d
    if kind=='calendar_days':return d-timedelta(days=n)
    return None

def days_after(d:date,n:int,kind:str,holidays:list[str]|None)->date|None:
    if kind=='calendar_days':return d+timedelta(days=n)
    if kind not in ('working_days','business_days') or holidays is None:return None
    h={as_date(x,'bank holiday') for x in holidays};count=0
    while count<n:
        d+=timedelta(days=1)
        if d.weekday()<5 and d not in h:count+=1
    return d

def deadlines(m:dict,lender:dict|None=None)->dict:
    dt=m.get('dates',{})
    holidays=dt.get('bank_holidays') if isinstance(dt.get('bank_holidays'),list) else None
    out=[]
    def add(key,title,d,trigger,auth=None,notes=''):
        out.append({'key':key,'title':title,'due_date':d.isoformat() if d else None,'trigger':trigger,
                    'basis':auth,'official_source':AUTHORITIES[auth]['url'] if auth else None,
                    'status':'provisional_requires_case_check' if d else 'unresolved','notes':notes})
    effective=as_date(dt.get('tax_effective_date'),'tax_effective_date')
    if effective:
        if m.get('jurisdiction')=='England':
            add('sdlt','SDLT return and payment',effective+timedelta(days=14),'tax_effective_date','hmrc_sdlt','Ordinary notifiable transaction only. Substantial performance and exemptions require solicitor review; banking cut-off may be earlier.')
        if m.get('jurisdiction')=='Wales':
            add('ltt','LTT return and payment',effective+timedelta(days=30),'tax_effective_date','wra_ltt','Ordinary notifiable transaction only; any tax due must be received by filing deadline. See https://www.gov.wales/pay-land-transaction-tax; review transaction/date/exclusions and banking cut-offs.')
    created=as_date(dt.get('company_charge_created'),'company_charge_created')
    if created and m.get('specialist',{}).get('uk_company_or_llp_borrower') is True:
        add('mr01','Companies House charge registration',created+timedelta(days=21),'company_charge_created','companies_house_mr01','21-day period begins the day after creation. Confirm charge regime and delivery/acceptance requirements; missed deadlines may need court order.')
    pr=as_date(dt.get('priority_search_receipt'),'priority_search_receipt')
    if pr:
        # Period only calculable with jurisdiction-specific holidays supplied and verified.
        p=days_after(pr,30,'working_days',holidays)
        add('priority','Priority search protection period',p,'priority_search_receipt','hmlr_pg12','Actual OS1/OS2 certificate/receipt and working-day bank holidays must be checked. To guarantee day-list entry by expiry, HMLR advises delivery by noon that day; confirm applicability and instructions.')
    contractual=as_date(dt.get('contractual_completion'),'contractual_completion')
    current=as_date(dt.get('agreed_extended_completion'),'agreed_extended_completion')
    if contractual:add('completion_original','Original contractual completion',contractual,'contractual_completion',None,'Read contract, special conditions, exchange evidence and any valid extension.')
    if current:add('completion_extended','Proposed/agreed extended completion',current,'agreed_extended_completion',None,'Check actual written extension and whether notice, interest and other rights were reserved.')
    notice=dt.get('auction_notice',{})
    if notice:
        signed=as_date(notice.get('served_on'),'auction_notice.served_on')
        count=notice.get('days')
        kind=notice.get('unit')
        if signed and isinstance(count,int) and count>0 and kind in ('calendar_days','working_days','business_days'):
            add('notice_to_complete','Notice to complete candidate period end',days_after(signed,count,kind,holidays),'auction_notice',None,'Not a legal determination; check contractual time origin/service, excluded days, termination, interest and actual notice wording.')
        else:add('notice_to_complete','Notice to complete deadline not established',None,'auction_notice',None,'Exact contract terms and proof of service required.')
    if lender and lender.get('notice') and m.get('dates',{}).get('target_completion'):
        notice=lender['notice'];target=as_date(dt['target_completion'],'target_completion')
        minimum=notice.get('minimum');unit=notice.get('unit')
        if isinstance(minimum,int) and minimum>=0:
            earliest=days_before(target,minimum,unit,holidays)
            add('lender_cot_notice','Indicative latest lender CoT/drawdown notice',earliest,'target_completion',None,'Public directory snapshot only; offer, lender business-day counting, portal acceptance and cut-off must be confirmed. Bank holiday list needed for working-day computation.')
    out.sort(key=lambda x:(x['due_date'] is None,x['due_date'] or '9999'))
    return {'deadlines':out,'date_engine':'illustrative; actual transaction, statutory trigger and contract must be solicitor-verified',
            'holidays_supplied':holidays is not None,'sources_checked_on':SOURCE_DATE}

def lender_lookup(name:str, directory:dict)->dict:
    matches=[];target=normalize('lender_name',name)
    if not target:return {'matches':[],'status':'unknown'}
    for x in directory.get('lenders',[]):
        names=[x.get('lender','')]+x.get('aliases',[])
        if any(normalize('lender_name',n)==target for n in names):matches.append(x)
    return {'matches':matches,'status':'located' if matches else 'unlisted_check_current_offer',
            'warning':'Match is a 2026 research snapshot, not confirmed current CoT routing, panel membership, offer conditions or lender consent.'}

def _scope_id(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _scope_set(values):
    """Never collapse duplicate entries or treat an empty scope as a match."""
    if not isinstance(values, list) or not values or not all(_scope_id(x) for x in values):
        return None
    unique = frozenset(values)
    return unique if len(unique) == len(values) else None


def _unique_records(rows, field):
    if not isinstance(rows, list):
        raise MatterError(f'Expected an array of records with {field}')
    index = {}
    for row in rows:
        key = row.get(field) if isinstance(row, dict) else None
        if _scope_id(key):
            index[key] = row if key not in index else None
    return index


def _review_date(value):
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return day if day.isoformat() == value else None


def _lender_scope(req, lender):
    """Return lender, facility, titles. Absent legacy fields are distinct from invalid fields."""
    keys = []
    for field, default in (('lender_id', 'id'), ('facility_id', 'facility_id')):
        value = req.get(field, lender.get(default))
        if field in req or default in lender:
            if not _scope_id(value) or (default in lender and lender[default] != value):
                return None
        keys.append(value)
    titles = None
    for field in ('title_numbers', 'covered_title_numbers'):
        if field in req:
            supplied = _scope_set(req[field])
            if supplied is None or (titles is not None and supplied != titles):
                return None
            titles = supplied
    return (*keys, titles)


def _decision_matches(req, scope, document):
    if scope is None:
        return False
    lender, facility, titles = scope
    # Optional metadata on the written decision must agree with the claimed scope.
    if ('lender_id' in document and document['lender_id'] != lender
            or 'facility_id' in document and (not facility or document['facility_id'] != facility)
            or 'title_numbers' in document and _scope_set(document['title_numbers']) != titles):
        return False
    decision = _review_date(req.get('lender_decision_date'))
    reviewed = _review_date(req.get('reviewed_at'))
    return bool(
        decision and reviewed and reviewed >= decision and _scope_id(req.get('reviewed_by'))
        and _scope_id(req.get('lender_decision_scope'))
        and req.get('decision_requirement_id') == req['id']
        and lender and req.get('decision_lender_id') == lender
        and titles and _scope_set(req.get('decision_title_numbers')) == titles
        and (('decision_facility_id' not in req and facility is None)
             or (facility and req.get('decision_facility_id') == facility))
    )


def _compatible_condition(parent, child):
    if parent is None or child is None:
        return False
    lender, facility, titles = parent
    other_lender, other_facility, other_titles = child
    return (facility == other_facility and other_lender in (None, lender)
            and (other_titles is None or other_titles == titles))


def evaluate_requirements(m: dict) -> tuple[list[dict], dict]:
    """Assess each record first, then resolve conditions from proven leaves only."""
    recs = m.get('requirements', [])
    by_id = _unique_records(recs, 'id')
    docs = _unique_records(m.get('documents', []), 'document_id')
    candidates = _unique_records(m.get('lender_condition_candidates', []), 'candidate_id')
    lender = m.get('lender', {})
    if not isinstance(lender, dict):
        raise MatterError('Lender must be an object')

    def current(key):
        doc = docs.get(key) if _scope_id(key) else None
        return (doc is not None and doc.get('review_state') != 'superseded'
                and not doc.get('superseded_by') and doc.get('superseded') is not True)

    def resolves(ref):
        # Legacy evidence references can carry a page or clause after the document ID.
        key = ref.strip()
        return bool(key) and current(key if key in docs else key.split(maxsplit=1)[0])

    issues, statuses, scopes, dependencies = [], {}, {}, {}
    open_rows, verified = set(), set()
    aliases={
        'verified_evidence':'verified',
        'written_acceptance':'accepted_by_lender', 'accepted_in_writing':'accepted_by_lender',
        'expressly_waived_in_writing':'waived_by_lender',
        'conditional_acceptance':'conditionally_accepted_by_lender',
        'conditionally_accepted':'conditionally_accepted_by_lender',
        'not_applicable_with_reason':'not_applicable',
    }
    accepted={'verified','accepted_by_lender','waived_by_lender','conditionally_accepted_by_lender','not_applicable'}
    for index, req in enumerate(recs):
        if not isinstance(req, dict) or not _scope_id(req.get('id')):
            raise MatterError('Each lender requirement needs a nonblank ID')
        rid = req['id']
        raw = req.get('status', 'outstanding')
        key = raw.strip().lower().replace(' ', '_') if isinstance(raw, str) else 'invalid'
        st = aliases.get(key, key)
        statuses[st] = statuses.get(st, 0) + 1
        refs = req.get('evidence_refs', [])
        evidence = refs if isinstance(refs, list) and all(isinstance(x, str) for x in refs) else []
        start = len(issues)
        if by_id[rid] is None:
            issues.append(issue('LENDER-DUPLICATE-'+rid, 'Duplicate lender requirement ID prevents reliable status tracking',
                                'critical', evidence, 'Assign a unique requirement ID and re-check dependent decisions.'))
        if type(req.get('blocking', True)) is not bool or type(req.get('superseded', False)) is not bool:
            raise MatterError('Requirement flags must be boolean')
        blocking = req.get('blocking', True)
        if st not in accepted and blocking:
            issues.append(issue('LENDER-'+rid, f"Lender requirement not completed: {req.get('description', rid)}",
                                'high', evidence, 'Obtain evidence and any necessary written lender decision.'))
        scope = scopes[rid] = _lender_scope(req, lender)
        if st == 'verified' and not (scope and evidence and all(map(resolves, evidence))
                                     and _scope_id(req.get('reviewed_by')) and _review_date(req.get('reviewed_at'))):
            issues.append(issue('LENDER-EVIDENCE-'+rid, 'Verified condition lacks current evidence, scope or review',
                                'high', evidence, 'Check the current documents, scope, review date and reviewer.'))
        if st in ('accepted_by_lender', 'waived_by_lender', 'conditionally_accepted_by_lender'):
            approval = req.get('lender_written_approval_ref')
            if not (current(approval) and _decision_matches(req, scope, docs[approval])
                    and refs == evidence and all(map(resolves, evidence))):
                waiver = st == 'waived_by_lender'
                code = 'LENDER-WAIVER-' if waiver else 'LENDER-ACCEPTANCE-'
                issues.append(issue(code+rid, 'Lender decision lacks a current written record, exact scope, valid dates or reviewer',
                                    'critical' if waiver else 'high', evidence,
                                    'Check written authority, lender, facility, condition, title set and review.'))
        if st == 'not_applicable' and not _scope_id(req.get('applicability_rationale')):
            issues.append(issue('LENDER-NA-'+rid, 'Non-applicable condition has no reason', 'medium', evidence,
                                'Record reviewed rationale and person approving non-applicability.'))
        source_id = req.get('source_document_id')
        candidate_ref = req.get('candidate_ref')
        if candidate_ref is not None and not _scope_id(candidate_ref):
            raise MatterError('Invalid lender candidate reference')
        candidate = candidates.get(candidate_ref)
        if (blocking or st in accepted) and (
                not current(source_id) or not _scope_id(req.get('source_locator')) or
                (candidate_ref is not None and (candidate is None or candidate.get('source_document_id') != source_id))):
            issues.append(issue('LENDER-SOURCE-'+rid, 'Lender condition missing current source or exact locator',
                                'medium', evidence, 'Link the current offer, candidate, clause or page.'))
        if req.get('superseded') is True:
            issues.append(issue('LENDER-SUPERSEDED-'+rid, 'Requirement decision refers to a superseded offer or instruction',
                                'critical', evidence, 'Reassess against the current offer and instructions.'))
        if len(issues) > start:
            open_rows.add(index)
        elif st == 'verified':
            verified.add(rid)
        if st == 'conditionally_accepted_by_lender' or req.get('conditional_requirements', []) != []:
            dependencies[index] = _scope_set(req.get('conditional_requirements'))

    # Propagate only from unambiguous verified leaves. Cycles and absent links never resolve.
    waiting, parents = {}, {}
    for index, deps in dependencies.items():
        rid = recs[index]['id']
        if deps and all(dep in verified and _compatible_condition(scopes[rid], scopes[dep]) for dep in deps):
            waiting[index] = len(deps)
            for dep in deps:
                parents.setdefault(dep, []).append(index)
    ready = list(verified - {recs[i]['id'] for i in dependencies})
    while ready:
        for index in parents.get(ready.pop(), ()):
            waiting[index] -= 1
            rid = recs[index]['id']
            if waiting[index] == 0 and rid in verified:
                ready.append(rid)
    for index in dependencies:
        if waiting.get(index) != 0:
            open_rows.add(index)
            rid = recs[index]['id']
            issues.append(issue('LENDER-CONDITIONAL-'+rid, 'Lender condition has unresolved or mismatched dependencies',
                                'high', [], 'Verify each distinct condition against current evidence and matching scope.'))
    return issues, {'total': len(recs), 'status_counts': statuses, 'open': len(open_rows)}


def security_preflight(m:dict)->list[dict]:
    out=[]
    for sec in m.get('securities',[]):
        if not isinstance(sec,dict):continue
        sid=sec.get('id','SEC-?');refs=sec.get('evidence_refs',[])
        if not sec.get('property_id') or not sec.get('title_number'):
            out.append(issue('SEC-IDENT-'+sid,'Security property/title not uniquely identified','high',refs,'Check full title, estate and legal owner.'))
        rank=sec.get('intended_rank')
        if rank in ('second','third','subsequent') and sec.get('existing_charge_review')!='verified':
            out.append(issue('SEC-RANK-'+sid,'Lower-ranking security without verified existing-charge analysis','critical',refs,'Review existing first charge, restrictions, consents and any priority/deed of postponement.'))
        if rank in ('second','third','subsequent') and sec.get('prior_mortgagee_consent') not in ('verified','not_required_with_reason'):
            out.append(issue('SEC-CONSENT-'+sid,'Prior chargee consent/priority position not verified','high',refs,'Check lender permission, registered restrictions and actual lender security instructions.'))
        if sec.get('third_party_owner') and sec.get('third_party_advice')!='reviewed':
            out.append(issue('SEC-THIRD-'+sid,'Third-party security advice/consent unreviewed','high',refs,'Establish authority, conflicts, identity, advice and execution requirements.'))
        if not sec.get('charge_instrument_ref'):
            out.append(issue('SEC-CHARGE-'+sid,'No security deed/charge instrument identified','high',refs,'Confirm correct legal charge per security asset; TR1 is not a charge over retained property.'))
        if sec.get('company_charge_filing')=='outstanding':
            out.append(issue('SEC-MR01-'+sid,'Company charge filing outstanding','high',refs,'Check correct charge date, certified instrument and registration deadline.'))
    return out

def money(value,label:str)->Decimal:
    if isinstance(value,bool) or value is None:raise MatterError(f'{label} invalid amount')
    try:n=Decimal(str(value).replace(',','').replace('£',''))
    except (InvalidOperation, ValueError) as e:raise MatterError(f'{label} invalid amount') from e
    if not n.is_finite() or n.as_tuple().exponent<-2:raise MatterError(f'{label}: amount requires at most two decimal places')
    return n.quantize(Decimal('0.01'))

def accounting(m:dict)->dict:
    from .reconciliation import reconcile_lines
    financials = m.get('financials', {})
    ledger = reconcile_lines(financials)
    result = _aggregate_accounting(m)
    if ledger is not None:
        result['ledger'] = ledger
        if ledger['discrepancies'] and result['state'] != 'insufficient_data':
            result['state'] = 'discrepancy_or_funding_gap'
    active = {d['document_id'] for d in m.get('documents', []) if d.get('review_state') != 'superseded'}
    stale = [key for key in financials.get('source_document_ids', []) if key not in active]
    if stale:
        result['stale_source_ids'] = stale
        result['arithmetic_state'] = result['state']
        result['state'] = 'stale_evidence'
    return result


def _aggregate_accounting(m:dict)->dict:
    f=m.get('financials',{})
    required=['purchase_price','deposit_paid','seller_balance_stated','lender_net_advance','client_funds_confirmed','costs_and_disbursements','tax_and_filing']
    missing=[k for k in required if f.get(k) is None]
    if missing:return {'state':'insufficient_data','missing':missing,'approved_for_funds_release':False}
    vals={k:money(f[k],k) for k in required}
    adj=sum((money(x.get('amount'),'adjustment') for x in f.get('seller_adjustments',[])),Decimal('0'))
    expected=vals['purchase_price']-vals['deposit_paid']+adj
    total_need=vals['seller_balance_stated']+vals['costs_and_disbursements']+vals['tax_and_filing']
    total_source=vals['lender_net_advance']+vals['client_funds_confirmed']
    seller_diff=expected-vals['seller_balance_stated'];fund_gap=total_need-total_source
    return {'state':'reconciled_arithmetically_only' if seller_diff==fund_gap==0 else 'discrepancy_or_funding_gap',
            'seller_expected':str(expected),'seller_stated':str(vals['seller_balance_stated']),
            'seller_discrepancy':str(seller_diff),'total_needed':str(total_need),
            'funds_recorded':str(total_source),'funding_shortfall_positive':str(fund_gap),
            'approved_for_funds_release':False,'warning':'Arithmetic excludes unrecorded interest, redemption changes, fees, retentions and bank verification; no actual money was inspected.'}

def registration_preflight(m:dict)->list[dict]:
    r=m.get('registration',{});o=[]
    if not r:return [issue('REG-UNASSESSED','No registration pack recorded','high',[],'Identify AP1/FR1/other route and required evidence.')]
    refs=r.get('evidence_refs',[])
    if r.get('application_type') not in ('AP1','FR1','other_reviewed'):
        o.append(issue('REG-FORM','Application route not confirmed','high',refs,'Confirm official prescribed form and specific transaction requirements.'))
    if not r.get('title_numbers') and r.get('application_type')!='FR1':
        o.append(issue('REG-TITLE','No title numbers provided for registered application','high',refs,'Compare with official copies and executed deeds.'))
    if not r.get('deeds_reviewed'):
        o.append(issue('REG-DEEDS','Executed deeds not confirmed as reviewed','high',refs,'Check actual original/electronic execution against current HMLR practice guides.'))
    for code, message, source in identity_findings(r.get('identity_verifications', [])):
        o.append(issue('REG-'+code, message, 'critical', refs, 'Review primary evidence with supervising practitioner.', 'solicitor', source))
    restrictions = r.get('restrictions', [])
    if not isinstance(restrictions, list):
        o.append(issue('REG-RESTRICTIONS-RECORD', 'Restrictions must be recorded as an array', 'critical', refs))
        restrictions = []
    for index, restriction in enumerate(restrictions, 1):
        if not isinstance(restriction, dict):
            o.append(issue(f'REG-RESTRICTION-{index}-RECORD', 'Restriction record must be an object', 'critical', refs))
            continue
        for code, message, source in certificate_findings(restriction):
            o.append(issue(f'REG-CERT-{index}-{code}', message, 'critical', refs,
                           'Review signed certificate and primary evidence with supervising practitioner.', 'solicitor', source))
    if any(not isinstance(x, dict) or x.get('status')!='satisfied_with_evidence' for x in restrictions):
        o.append(issue('REG-RESTRICTION','Title restriction not evidenced as satisfied','critical',refs,'Obtain proper consent, certificate or other compliance evidence.'))
    if r.get('tax_return_required') and not r.get('tax_certificate_ref'):
        o.append(issue('REG-TAX','Missing tax certificate/evidence','high',refs,'Check SDLT5/LTT certificate or applicable no-return grounds.'))
    if r.get('fee_checked_against_live_scale') is not True:
        o.append(issue('REG-FEE','HMLR fee unverified','medium',refs,'Check current HMLR fee order and application method.'))
    if r.get('priority_result_reviewed') is not True:
        o.append(issue('REG-PRIORITY','Priority search not evidenced/reviewed','high',refs,'Verify current OS1/OS2 result, beneficiary and protection period.'))
    if r.get('filing_acknowledgement') and not r.get('registration_completed_evidence'):
        o.append(issue('REG-PENDING','Application lodged but registration not confirmed','medium',refs,'Monitor requisitions, register changes and lender charge priority.'))
    return o

SIGNING_SOURCES = {
    'conventional_deed': 'hmlr_pg8',
    'mercury': 'hmlr_pg82',
    'conveyancer_certified': 'hmlr_pg82',
    'qes_notice2': 'hmlr_notice2',
    'digital_mortgage_notice1': 'hmlr_notice1',
}
SIGNATORY_FLAGS = {
    'individual': 'signatory_is_individual',
    'uk_company': 'signatory_is_company',
    'overseas_company': 'signatory_is_overseas_company',
    'llp': 'signatory_is_llp',
}
WITNESS_ROUTES = ('individual_with_witness', 'director_with_witness')
COMPANY_MODES = ('two_directors', 'director_and_secretary', 'director_plus_witness', 'common_seal')


def _has_text(value):
    return isinstance(value, str) and bool(value.strip())


def _signing_lender_relevant(m, method):
    lender = m.get('lender')
    roles = m.get('roles')
    return bool(
        method == 'digital_mortgage_notice1'
        or (isinstance(lender, dict) and _has_text(lender.get('name')))
        or (isinstance(roles, list) and any(
            isinstance(role, str) and role.strip().casefold() in ('borrower', 'lender')
            for role in roles
        ))
        or m.get('securities')
        or m.get('requirements')
    )


def execution_preflight(m:dict)->list[dict]:
    result=[]
    for index, x in enumerate(m.get('execution', []), start=1):
        if not isinstance(x, dict):
            result.append(issue(f'EXEC-RECORD-row-{index}', 'Execution record must be an object',
                'high', [], 'Provide a reviewed execution record.', 'solicitor', 'hmlr_pg8'))
            continue

        raw_ref=x.get('document_id')
        ref=raw_ref.strip() if _has_text(raw_ref) else f'row-{index}'
        e=[ref] if _has_text(raw_ref) else []
        method=x.get('signing_method')
        known=isinstance(method, str) and method in SIGNING_SOURCES
        source=SIGNING_SOURCES[method] if known else 'hmlr_pg8'

        def add(code, title, action, level='high', authority=None):
            result.append(issue(code+'-'+ref, title, level, e, action, 'solicitor', authority or source))

        def require_fields(code, fields, message, *, authority=None):
            missing=[field for field in fields if x.get(field) is not True]
            if missing:
                add(code,message,'Record verified evidence for: '+', '.join(missing)+
                    '. Do not infer satisfaction from a platform label or a signature image.', authority=authority)

        def check_witness():
            if (x.get('witness_signature_verified') is not True or not _has_text(x.get('witness_name'))
                    or not _has_text(x.get('witness_address'))):
                add('EXEC-WIT','Witness signature or particulars are incomplete',
                    'Verify the actual witness signature, legible name and full address on the executed instrument.',
                    authority='hmlr_pg8')

        if not _has_text(raw_ref):
            add('EXEC-DOCUMENT','Missing or malformed execution document ID',
                'Link this execution record to a nonblank document ID in the matter register.')
        if not _has_text(x.get('signatory_capacity')):
            add('EXEC-CAP','Signatory authority/capacity not documented',
                'Check proprietor, attorney, office and authority under appropriate law.')
        if x.get('electronic_signature') and x.get('electronic_signing_route_reviewed') is not True:
            add('EXEC-ESIG','Electronic-signature method requires independent legal review',
                'Apply the relevant current HMLR practice guide and lender/transaction restrictions.')
        if x.get('status') != 'original_reviewed':
            add('EXEC-ORIGINAL','Execution original/electronic source not reviewed',
                'Visual verification of signed instrument is required.')
        if not known:
            add('EXEC-METHOD','Signing method is missing or unsupported',
                'Identify and separately review the actual signing method. A legacy execution route is not a signing-method decision.')
            if x.get('execution_route') in WITNESS_ROUTES:
                check_witness()
            continue

        refs=x.get('signing_evidence_refs')
        if not isinstance(refs,list) or not refs or not all(_has_text(value) for value in refs):
            add('EXEC-EVIDENCE','Signing route evidence is not referenced',
                'Link the executed instrument, identity/authority material, platform validation and approval records in approved storage.')
        revision=x.get('instrument_revision')
        if not _has_text(revision):
            add('EXEC-REVISION','Exact signing instrument revision is not recorded',
                'Record a stable document version or content fingerprint and refresh decisions when the instrument or method changes.')

        def decision_matches(prefix):
            return bool(_has_text(raw_ref) and _has_text(revision)
                and x.get(prefix+'_document_id') == raw_ref
                and x.get(prefix+'_instrument_revision') == revision
                and x.get(prefix+'_signing_method') == method)

        lender_na=(x.get('lender_signing_applicability') == 'not_applicable'
            and not _signing_lender_relevant(m, method)
            and _has_text(x.get('lender_nonapplicability_reason'))
            and _has_text(x.get('lender_nonapplicability_evidence_ref'))
            and _has_text(x.get('lender_nonapplicability_reviewed_by'))
            and decision_matches('lender_nonapplicability'))
        if not lender_na:
            if (x.get('lender_signing_applicability') == 'not_applicable'
                    or x.get('lender_requirements_checked') is not True
                    or x.get('lender_accepts_signing_method') is not True):
                add('EXEC-LENDER','Lender signing applicability or acceptance remains unresolved',
                    'Confirm the lender and actual product instructions, or record evidenced non-applicability for this instrument and method.',
                    authority='uk_finance')
            elif not _has_text(x.get('lender_signing_decision_ref')) or not decision_matches('lender_decision'):
                add('EXEC-LENDER-EVIDENCE','Lender signing decision lacks evidence or matches a different instrument or method',
                    'Link current binding instructions or a written decision to this exact document, revision and signing method.',
                    authority='uk_finance')
        if (x.get('internal_signing_approval') is not True
                or not all(_has_text(x.get(field)) for field in (
                    'internal_signing_approver', 'internal_approval_date', 'internal_approval_ref'))
                or not decision_matches('internal_approval')):
            add('EXEC-APPROVAL','Current professional approval of the signing method is not evidenced',
                'Record the responsible solicitor, date and evidence and bind the decision to this exact document, revision and method.')

        kind=x.get('signatory_type')
        legacy_types={name for name, flag in SIGNATORY_FLAGS.items() if x.get(flag) is True}
        if method != 'digital_mortgage_notice1' and (
                kind not in (*SIGNATORY_FLAGS, 'other_reviewed')
                or not _has_text(x.get('signatory_classification_evidence_ref'))
                or any(
                    flag in x and (type(x[flag]) is not bool or x[flag] != (kind == name))
                    for name, flag in SIGNATORY_FLAGS.items()
                )):
            add('EXEC-SIGNATORY-TYPE','Signatory classification is missing, unverified or contradictory',
                'Record a reviewed signatory type and evidence for the selected legal capacity; do not rely on undefined flags.')

        is_company=kind == 'uk_company' or 'uk_company' in legacy_types
        is_individual=kind == 'individual' or 'individual' in legacy_types
        is_llp=kind == 'llp' or 'llp' in legacy_types
        is_overseas=kind == 'overseas_company' or 'overseas_company' in legacy_types
        mode=x.get('company_signing_mode')
        has_witness=(x.get('deed_requires_attesting_witness') is True
            or x.get('execution_route') in WITNESS_ROUTES or mode == 'director_plus_witness')
        if method in ('conventional_deed','mercury','conveyancer_certified'):
            has_witness=has_witness or is_individual
            if (type(x.get('deed_requires_attesting_witness')) is not bool
                    or x.get('deed_requires_attesting_witness') != has_witness
                    or not _has_text(x.get('witness_applicability_evidence_ref'))):
                add('EXEC-WITNESS-APPLICABILITY','Deed-witness applicability is unverified or contradictory',
                    'Record the applicable attestation route and evidence; a missing or false flag cannot disapply a required witness.',
                    authority='hmlr_pg8')
            if has_witness:
                check_witness()
            if is_company and mode not in COMPANY_MODES:
                add('EXEC-COMPANY-MODE','Company deed execution route is not identified',
                    'Confirm the actual legal execution route, prescribed wording and relevant authority.', authority='hmlr_pg8')
            if is_company and mode in ('two_directors','director_and_secretary') and (
                    type(x.get('company_signatory_count')) is not int or x['company_signatory_count'] != 2
                    or x.get('company_required_signatories_verified_on_instrument') is not True
                    or not _has_text(x.get('company_signatory_evidence_ref'))):
                add('EXEC-COMPANY-SIGNATORIES','Required company signatories on the instrument are unverified',
                    'Check the two actual signatures and offices/capacities against the executed original and record the evidence.',
                    authority='hmlr_pg8')

        if method=='conventional_deed':
            require_fields('EXEC-CONVENTIONAL',('deed_execution_form_checked','deed_delivery_confirmed'),
                'Conventional deed form and delivery are unverified')
            if has_witness:
                if is_company or not is_individual:
                    require_fields('EXEC-CONVENTIONAL-COMPANY-WITNESS',('witness_physically_present_for_signature','witness_attestation_complete'),
                        'Deed witness presence and attestation are unverified')
                else:
                    require_fields('EXEC-CONVENTIONAL-WITNESS',('individual_witness_physically_present','individual_attestation_complete'),
                        'Individual deed witness formalities are unverified')
            if is_company:
                require_fields('EXEC-CONVENTIONAL-COMPANY',('company_execution_authority_confirmed',),
                    'Company authority for deed execution is unverified')
        if method=='qes_notice2':
            require_fields('EXEC-QES-HMLR',(
                'registered_estate','registrable_disposition','effective_date_time_provided',
                'qes_effective_date_time_mechanism_validated_before_signing',
                'one_document_signed_by_all_required_signatories','all_required_signatures_are_qes',
                'qes_embedded_timestamps','qes_ltv_enabled','qes_signature_validated',
                'final_document_integrity_verified','notice2_form_and_signature_block_checked',
                'party_names_consistent_across_register_application_document_and_signer_identity',
                'registration_channel_drs_or_business_gateway'),
                'Notice 2 QES disposition conditions are unverified or incomplete')
            if x.get('registered_estate') is not True or x.get('registrable_disposition') is not True:
                result.append(issue('EXEC-QES-SCOPE-'+ref,'Notice 2 scope is not established','critical',e,
                    'Confirm a disposition of a registered estate/charge that is required to be completed by registration; Notice 2 is not a route for unregistered land.','solicitor',source))
            if x.get('company_signing_mode')=='director_plus_witness':
                result.append(issue('EXEC-QES-COMPANY-'+ref,'A company director plus witness is not an accepted Notice 2 signature route','critical',e,
                    'Use the Notice 2 block and two QES-authorised signatories (two directors, or a director and secretary), or choose a separately reviewed deed route.','solicitor',source))
            elif is_company and (type(x.get('company_signatory_count')) is not int or x['company_signatory_count']!=2 or x.get('company_signing_mode') not in ('two_directors','director_and_secretary')):
                result.append(issue('EXEC-QES-COMPANY-'+ref,'Notice 2 company execution does not show two authorised signatories','critical',e,
                    'Verify authority and use the applicable Notice 2 company signature block.','solicitor',source))
            if is_llp and (type(x.get('llp_member_signatory_count')) is not int
                    or x['llp_member_signatory_count'] != 2
                    or x.get('notice2_llp_membership_and_signatures_verified') is not True
                    or not _has_text(x.get('notice2_llp_member_evidence_ref'))):
                add('EXEC-QES-LLP','Notice 2 LLP member signatures are not verified',
                    'Check both signers are LLP members and their QES are on the same instrument; link the evidence.', 'critical')
            if is_overseas:
                require_fields('EXEC-QES-OVERSEAS',('overseas_company_law_and_authority_checked',),
                    'Overseas-company authority for the Notice 2 signature block is unverified')
            if x.get('signer_is_agent_for_corporation') is True or x.get('agent_signs_for_trustees') is True:
                result.append(issue('EXEC-QES-AGENT-'+ref,'The proposed Notice 2 agent route is not accepted for this corporate/trustee capacity','critical',e,
                    'PG85 only describes acceptance of an agent acting for an individual, subject to evidenced authority; assess trustee overreaching and corporate execution separately.','solicitor','hmlr_pg85'))
            agency=x.get('notice2_agency_capacity')
            if agency not in ('no_agent','individual_agent') or not _has_text(x.get('notice2_agency_classification_ref')):
                add('EXEC-QES-AGENCY','Notice 2 agency classification is unverified',
                    'Record whether the signer acts personally or under evidenced authority for an individual.', authority='hmlr_pg85')
            if x.get('signer_is_agent_for_individual') is True and agency != 'individual_agent':
                add('EXEC-QES-AGENCY-CONFLICT','Notice 2 agency classification contradicts the execution record',
                    'Reconcile the actual signatory and principal before proceeding.', authority='hmlr_pg85')
            if (agency == 'individual_agent' or x.get('signer_is_agent_for_individual') is True) and (
                    not is_individual or is_company or is_llp or is_overseas
                    or x.get('notice2_individual_agent_authority_verified') is not True
                    or not _has_text(x.get('notice2_individual_agent_authority_ref'))):
                add('EXEC-QES-AGENT-AUTHORITY','Authority of a Notice 2 agent acting for an individual is unverified',
                    'Verify the individual principal’s authority to this signatory for the exact disposition and retain the primary evidence.',
                    'critical',authority='hmlr_pg85')
            if x.get('signatory_type') == 'other_reviewed':
                require_fields('EXEC-QES-OTHER-SIGNER',('notice2_other_signatory_route_confirmed',),
                    'Other signatory route requires specific review against the current Notice')
            if has_witness:
                add('EXEC-QES-WITNESS-ROUTE','Do not use a deed witness route in place of a Notice 2 signature block',
                    'Verify the current Notice 2 block or use a separately reviewed deed route.', 'critical',authority='hmlr_pg85')
            if x.get('qes_any_post_signature_edit') is True:
                result.append(issue('EXEC-QES-INTEGRITY-'+ref,'The QES document was changed after signing','critical',e,
                    'Do not lodge it as an effective Notice 2 dispositionary document; obtain a fresh valid execution or review the distinct PG85 correction route.','solicitor',source))
            if x.get('separate_counterparts_or_mixed_execution') is True:
                result.append(issue('EXEC-QES-SINGLE-'+ref,'Notice 2 requires one document signed by all signatories','critical',e,
                    'Do not combine a QES dispositionary document with wet-ink or other-signature counterparts. Rebuild and execute one compliant document.','solicitor',source))
            kind=x.get('document_kind')
            if kind=='transfer':
                require_fields('EXEC-QES-TRANSFER',('notice2_transfer_panels_and_effective_time_checked','transferee_signature_requirement_assessed'),
                    'Notice 2 transfer form and signatory requirements are unverified')
            elif kind=='charge':
                require_fields('EXEC-QES-CHARGE',('notice2_ch1_panels_and_effective_time_checked','further_advance_lender_signature_assessed'),
                    'Notice 2 charge form and any lender signature requirement are unverified')
            elif kind=='lease':
                require_fields('EXEC-QES-LEASE',('lease_registrability_basis_checked','notice2_lr1_and_effective_time_checked'),
                    'Lease registrability and Notice 2 prescribed-clause changes are unverified')
            elif kind not in ('other_registrable_disposition',):
                result.append(issue('EXEC-QES-KIND-'+ref,'The Notice 2 disposition type is not classified','high',e,
                    'Identify whether this is a transfer, charge, registrable lease or other registrable disposition and check the applicable Notice 2 form and blocks.','solicitor',source))
        elif method=='digital_mortgage_notice1':
            if x.get('document_kind')!='digital_mortgage':
                result.append(issue('EXEC-DM-KIND-'+ref,'Notice 1 route is selected for a non-digital-mortgage instrument','critical',e,
                    'Confirm the HMLR-generated digital mortgage instrument and current Notice 1 template/API route.','solicitor',source))
            require_fields('EXEC-DM-HMLR',(
                'registered_estate','single_registered_title_whole_estate',
                'remortgage_and_existing_charge_discharge','first_charge','hmlr_digital_mortgage_template_and_api',
                'all_borrowers_signed_personally_in_hmlr_service','identity_checks_confirmed_before_signing',
                'authorised_subscriber_makes_effective','business_gateway_registration',
                'all_other_notice1_conditions_checked'),
                'Notice 1 digital mortgage conditions are unverified or incomplete')
            count=x.get('notice1_borrower_count')
            if (type(count) is not int or count < 1
                    or x.get('notice1_all_borrowers_individual_registered_proprietors') is not True
                    or not _has_text(x.get('notice1_borrower_structure_evidence_ref'))):
                add('EXEC-DM-BORROWERS','Notice 1 borrower structure is not evidenced',
                    'Account for every borrower and verify they are individual registered proprietors. Joint individual borrowers are not prohibited.')
            if any(x.get(flag) is True for flag in ('corporate_borrower', 'corporate_joint_borrower')):
                add('EXEC-DM-CORPORATE','Notice 1 excludes a body corporate as any borrower',
                    'Obtain current lender instructions and choose a separately reviewed alternative.', 'critical')
        elif method in ('mercury','conveyancer_certified'):
            require_fields('EXEC-PG82-TABLE',('pg82_signature_table_checked',),
                'The current PG82 Signature Table eligibility is unverified')
            if x.get('document_kind')=='digital_mortgage':
                result.append(issue('EXEC-PG82-DIGITAL-MORTGAGE-'+ref,'Mercury and CCES are not accepted for digital mortgages','critical',e,
                    'Follow the separate Notice 1 digital mortgage service and current lender template.','solicitor',source))
            if x.get('document_kind') not in ('transfer','charge','lease','other_pg82_listed','digital_mortgage'):
                result.append(issue('EXEC-PG82-KIND-'+ref,'The document type is not mapped to the current PG82 Signature Table','high',e,
                    'Confirm the exact document row and signing method in the current PG82 table; do not infer acceptance from a similar instrument.','solicitor',source))
            if method=='mercury':
                require_fields('EXEC-MERCURY',('all_relevant_parties_represented_or_pg82_exception','wet_ink_signature_page','final_document_and_page_returned_together','single_copy_assembled_and_conveyancer_certified'),
                    'PG82 Mercury process is unverified or incomplete')
                require_fields('EXEC-MERCURY-DEED',('deed_delivery_confirmed','deed_execution_form_checked'),
                    'Underlying deed formalities or delivery are unverified')
                if has_witness:
                    require_fields('EXEC-MERCURY-WITNESS',('witness_physically_present_for_signature','witness_attestation_complete'),
                        'Mercury deed witness presence is unverified')
            else:
                require_fields('EXEC-CCES',('conveyancer_controls_platform','deed_dated_in_platform_at_completion','regulated_conveyancer_certificate_signed','certified_original_document_retained'),
                    'PG82 conveyancer-certified signature process is unverified or incomplete')
                require_fields('EXEC-CCES-DEED',('deed_delivery_confirmed','deed_execution_form_checked'),
                    'Underlying deed formalities or delivery are unverified')
                if has_witness:
                    require_fields('EXEC-CCES-WITNESS',('witness_physically_present_for_signature','witness_attestation_complete','signatory_and_witness_use_same_platform_process'),
                        'CCES deed witness presence is unverified')
            if is_company and (mode in ('two_directors','director_and_secretary') or x.get('company_signatory_count')==2):
                require_fields('EXEC-PG82-COMPANY',('company_two_signatories_same_document_and_method',),
                    'PG82 company two-authorised-signatory process is unverified')
    return result

SPECIALIST_CHECKS = {
 'leasehold': [('lease_reviewed','Lease and variations not reviewed'),('management_pack_reviewed','Management information not reviewed'),('notices_and_restrictions_checked','Notices and restrictions unchecked')],
 'building_safety': [('applicability_reviewed','Building Safety Act applicability not established'),('certificates_reviewed','Landlord/leaseholder certificate evidence unreviewed')],
 'tenancy': [('occupation_checked','Occupation and tenancy position unverified'),('lender_reportability_checked','Tenancy position not reconciled with lender requirements')],
 'unregistered': [('epitome_reviewed','Unregistered title deeds/epitome not reviewed'),('land_charges_search_reviewed','Land Charges searches not reviewed'),('first_registration_evidence_checked','First registration evidence unreviewed')],
 'commercial': [('vat_togc_checked','VAT, option to tax or TOGC status not analysed'),('lta_1954_checked','LTA 1954 status unreviewed')],
 'probate_trust': [('authority_reviewed','Representative/trustee authority unverified'),('execution_authority_reviewed','Execution power not reviewed')],
 'new_build': [('planning_and_building_docs_reviewed','Planning/building approvals not reviewed'),('warranty_reviewed','Warranty/security acceptance unreviewed')],
}

def specialist_preflight(m:dict)->list[dict]:
    s=m.get('specialist',{});result=[]
    for category,checks in SPECIALIST_CHECKS.items():
        data=s.get(category)
        if not isinstance(data,dict) or not data.get('applicable'):continue
        for field,title in checks:
            if data.get(field) is not True:
                result.append(issue('SP-'+category.upper()+'-'+field,title,'medium',data.get('evidence_refs',[]),'Obtain primary documents and solicitor review; do not infer satisfaction.'))
    return result

def review(m:dict,lender_dir:dict|None=None)->dict:
    errors=validate_matter(m)
    if errors:raise MatterError('; '.join(errors))
    issues=[]
    if m.get('building_society_executions'):
        from .engine import review_matter
        result = review_matter({'building_society_executions': m['building_society_executions']})
        for number, finding in enumerate(result['issues'], 1):
            entry = issue(f'BUILDING-SOCIETY-{number}', finding['recorded_fact'], 'high',
                          [finding['evidence_ref']], finding['next_action'], 'solicitor')
            for field in ('authority_url', 'execution_date', 'application_date', 'form', 'method',
                          'record_index', 'evidence_location', 'completion_blocker'):
                if field in finding:
                    entry[field] = finding[field]
            issues.append(entry)
    for c in contradictions(m):
        refs=[f"{entry.get('document_id')} {entry.get('locator')}" for variant in c['variants'] for entry in variant]
        issues.append(issue('FACT-'+c['field'].upper(),'Contradictory '+c['field']+' in matter evidence',c['severity'],refs,c['action']))
    lender_result={'status':'not_evaluated'}
    if m.get('lender',{}).get('name'):
        lender_result=lender_lookup(m['lender']['name'],lender_dir or {'lenders':[]})
        if not lender_result['matches']:
            issues.append(issue('LENDER-NOT-FOUND','Lender product/routing unverified','medium',[],'Check live mortgage offer, panel, current Part 2 and lender instructions.'))
        elif len(lender_result['matches'])>1:
            issues.append(issue('LENDER-AMBIGUOUS','Multiple lender directory matches','high',[],'Resolve exact legal entity and product before selecting CoT/RoT.'))
        if not m.get('lender',{}).get('live_instructions_checked'):
            issues.append(issue('LENDER-LIVE','Live offer/handbook/special conditions not confirmed','high',[],'Check live lender instructions and version before drawdown/certification.'))
    reqissues,reqsummary=evaluate_requirements(m);issues.extend(reqissues)
    linked={x.get('candidate_ref') for x in m.get('requirements',[]) if isinstance(x,dict)}
    retired = {d['document_id'] for d in m.get('documents', []) if d.get('review_state') == 'superseded'}
    untriaged=[x for x in m.get('lender_condition_candidates',[]) if x.get('candidate_id') not in linked
               and x.get('source_document_id') not in retired]
    if untriaged:
        issues.append(issue('LENDER-CANDIDATES','Potential mortgage-offer conditions require triage against the full originals','high',
            [x.get('source_document_id','?')+' '+x.get('source_locator','?') for x in untriaged[:15]],
            'Review every candidate against original offer and Part 2/3; record actual conditions under requirements with candidate_ref, proper source locator and status outstanding.'))
    reqsummary['untriaged_text_candidates']=len(untriaged)
    issues.extend(security_preflight(m))
    issues.extend(registration_preflight(m))
    if m.get('registration'):
        from .matter_lifecycle import form_preflight, requisitions
        issues.extend(form_preflight(m)['issues'])
        for rec in requisitions(m)['items']:
            if rec['status'] not in ('closed_confirmed','cancelled'):
                issues.append(issue('REG-REQ-'+rec['id'],'HMLR requisition not confirmed closed','high',rec['evidence_refs'],'Verify original requisition, actual deadline, acknowledgement and required supporting documents.'))
    issues.extend(execution_preflight(m))
    issues.extend(specialist_preflight(m))
    financial=accounting(m)
    if financial.get('stale_source_ids'):
        issues.append(issue('FUNDS-STALE', 'Financial inputs cite superseded evidence', 'critical',
                            financial['stale_source_ids'], 'Recheck the figures and cite the current documents.'))
    arithmetic = financial.get('arithmetic_state', financial['state'])
    if arithmetic=='discrepancy_or_funding_gap' or financial.get('ledger', {}).get('discrepancies'):
        issues.append(issue('FUNDS-RECON','Completion figures not reconciled','critical',[],'Resolve seller statement and funding shortfall with authorised staff; independent bank detail checks required.'))
    if arithmetic=='insufficient_data':
        issues.append(issue('FUNDS-MISSING','Completion money evidence incomplete','high',[],'Obtain verified completion statement and financial inputs; no funds release.'))
    from .revisions import summary
    docs=[d for d in m.get('documents', []) if d.get('review_state') != 'superseded']
    revisions={}
    for d in docs:
        if d.get('document_type') and d.get('sha256'):
            revisions.setdefault(d['document_type'],set()).add(d['sha256'])
    for dtype,hashes in revisions.items():
        if len(hashes)>1 and any(d.get('document_type')==dtype and d.get('review_state')!='superseded' for d in docs):
            issues.append(issue('DOC-VERSION-'+dtype.upper(),'Multiple versions of document type '+dtype+' remain on file','medium',[d.get('document_id','?') for d in docs if d.get('document_type')==dtype], 'Identify controlling revision; compare all operative changes and avoid executing a superseded document.'))
    if not docs:issues.append(issue('DOC-NONE','No matter documents on record','high',[],'Register and review source documents.'))
    elif any(x.get('review_state')!='reviewed_by_lawyer' for x in docs):
        issues.append(issue('DOC-UNREVIEWED','Some documents remain unreviewed or machine-extracted only','medium',[x.get('document_id','?') for x in docs if x.get('review_state')!='reviewed_by_lawyer'],'Solicitor to check relevant originals and source evidence.'))
    h=m.get('review',{})
    if h.get('decision') not in ('approved','lawyer-approved') or not h.get('reviewer') or not h.get('reviewed_at'):
        issues.append(issue('LEGAL-SIGNOFF','Qualified lawyer review is outstanding','critical',[],'Obtain actual matter-specific sign-off through firm-approved process.'))
    match=lender_result['matches'][0] if len(lender_result.get('matches',[]))==1 else None
    dd=deadlines(m,match)
    tasks=[{'issue_id':x['id'],'action':x['suggested_action'],'status':'outstanding','owner':x['owner'],'deadline':None} for x in issues]
    return {'matter_id':m['matter_id'],'generated_at':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(timespec='seconds'),
            'review_type':'supervised_preflight_not_legal_opinion','issue_count':len(issues),
            'risk_level':max((x['severity'] for x in issues),key=lambda x:RISK[x],default='info'),
            'issues':issues,'requirements':reqsummary,'lender':lender_result,'securities_count':len(m.get('securities',[])),
            'evidence_revisions':summary(m),'financial_reconciliation':financial,'deadlines':dd,'actions':tasks,
            'ready_to_certify':False,'ready_to_exchange':False,'ready_to_release_funds':False,'ready_to_file':False,
            'authority_sources':AUTHORITIES,
            'limitations':['AI cannot certify title, confirm true lender consent, verify client account funds or file forms.',
                           'Source snapshots and proposed dates require live matter-specific review.',
                           'All extracted observations are candidates, not independently verified facts.']}
