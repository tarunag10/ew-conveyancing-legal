"""Deterministic, evidence-record-only pre-delivery checks for conveyancing legal packs.

Does NOT extract facts from original documents, validate legal conclusions, authenticate
signatures, establish lender approval, or authorise conveyancing acts. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys
from typing import Any

from . import __version__

VERSION = '0.5.4'
REQUIRED_REPORT_SECTIONS = (
    'inventory', 'executive_summary', 'document_analysis', 'contract_schedule',
    'title_and_deeds', 'planning_and_works', 'enquiries', 'readiness', 'recommendations',
)
AUCTION_CONTRACT_TOPICS = (
    'lot_and_title', 'auction_and_contract_trigger', 'condition_versions_addenda',
    'deposit_and_holder', 'buyer_premium_fees', 'completion_period',
    'completion_day_definition', 'interest_and_default', 'notice_to_complete',
    'search_reimbursements_and_extra_costs', 'tax_and_vat', 'insurance_risk',
    'title_guarantee', 'restrictions_and_discharge', 'rights_and_covenants',
    'occupation_and_vacant_possession', 'warranties_and_exclusions',
    'transfer_execution', 'purchaser_indemnities',
)
DOCUMENT_STATUSES = {'reviewed', 'partial', 'unreadable', 'missing', 'duplicate', 'superseded', 'unassessed'}
TERM_STATUSES = {'evidenced', 'not_applicable', 'unverified'}
MANDATORY_EMAIL_TOPICS = {
    'deposit_and_holder', 'buyer_premium_fees', 'completion_period',
    'interest_and_default', 'notice_to_complete',
    'search_reimbursements_and_extra_costs', 'tax_and_vat', 'insurance_risk',
    'title_guarantee', 'restrictions_and_discharge', 'rights_and_covenants',
    'occupation_and_vacant_possession', 'warranties_and_exclusions',
    'transfer_execution', 'purchaser_indemnities',
}
RISK_LEVELS = {'R0', 'R1', 'R2', 'R3', 'R4'}


def _present(x: Any) -> bool:
    return x is not None and (bool(x.strip()) if isinstance(x, str) else bool(x))


def _iso(value: Any) -> date | None:
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _failure(code: str, message: str, pointer: str, severity: str = 'error') -> dict[str, str]:
    return {'code': code, 'severity': severity, 'pointer': pointer, 'message': message}


def add_business_days(start: date, count: int, bank_holidays: set[date]) -> date:
    """Exclusive start, weekends and caller-provided holiday dates excluded.

    The holiday set MUST come from an independently checked source, not this function.
    This function implements arithmetic only and does not interpret contract wording.
    """
    from .deadline_rules import count_days
    if type(count) is not int or count < 1:
        raise ValueError('business day count must be positive')
    result, _ = count_days(start, count, working=True, holidays=bank_holidays)
    if result is None:
        raise ValueError('business day range exhausted')
    return result


def file_digest(path: Path) -> str:
    """SHA-256 of actual bytes; never rely on file name or length."""
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def safe_file(root: Path, relative: Any) -> Path | None:
    """Resolve local source paths without traversing outside authorised root."""
    if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
        return None
    base = root.resolve()
    candidate = (base / relative).resolve()
    if not candidate.is_relative_to(base) or not candidate.is_file():
        return None
    return candidate


def _substantive_anchor(text: str, marker: str, assertion: Any) -> bool:
    """Require a traceable factual phrase immediately after the relevant marker.

    This tests text correspondence, not semantic legal truth. The text of the
    final artifact must still be independently read before release.
    """
    if not isinstance(assertion,str) or not assertion.strip():
        return False
    normalized=lambda s:re.sub(r'\s+', ' ', s).casefold().strip()
    for match in re.finditer(re.escape(marker), text):
        tail=normalized(text[match.end():match.end()+600])
        if normalized(assertion) in tail:
            return True
    return False


def generate_schedule(record: dict[str,Any], title: str='Legal Pack Material Findings Schedule') -> str:
    """Mechanical schedule of input facts; does not verify their accuracy."""
    lines=['# '+title,'','Draft schedule. Facts require source verification and solicitor review.','']
    for f in record.get('findings',[]):
        if not isinstance(f,dict):continue
        if f.get('risk') in ('R2','R3','R4') or f.get('material') is True or f.get('is_deadline_or_payment') is True:
            lines.append('['+str(f.get('id','UNNUMBERED'))+'] '+str(f.get('fact','NOT PROVIDED')))
            lines.append('Source: '+str(f.get('document_id','MISSING'))+', '+str(f.get('locator','MISSING')))
            lines.append('Action: '+str(f.get('enquiry_or_resolution') or f.get('action') or 'OUTSTANDING'))
            lines.append('')
    for topic,term in (record.get('contract_terms') or {}).items():
        if topic in MANDATORY_EMAIL_TOPICS and isinstance(term,dict) and term.get('status')=='evidenced':
            lines.append('[CT:'+topic+'] '+str(term.get('value','NOT PROVIDED')))
            lines.append('Source: '+str(term.get('document_id','MISSING'))+', '+str(term.get('locator','MISSING')))
            lines.append('')
    return '\n'.join(lines)


def validate(record: Any, source_root: Path | None = None) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    def issue(code: str, msg: str, pointer: str, severity: str = 'error') -> None:
        errors.append(_failure(code, msg, pointer, severity))
    if not isinstance(record, dict):
        return {'status': 'INCOMPLETE', 'complete': False, 'errors': [_failure('invalid_record','Root must be a JSON object','$')], 'summary': {}}

    kind = record.get('review_type')
    if kind not in ('auction', 'purchase', 'other_pack'):
        issue('review_type', 'review_type must be auction, purchase or other_pack', '$.review_type')
    request_email = record.get('supervisor_email_requested')
    if not isinstance(request_email, bool):
        issue('email_intent', 'Specify supervisor_email_requested as a boolean', '$.supervisor_email_requested')
    docs = record.get('documents')
    if not isinstance(docs, list) or not docs:
        issue('document_register', 'Document register is required and must not be empty', '$.documents')
        docs = []
    ids: set[str] = set()
    known_ids: set[str] = set()
    for i, d in enumerate(docs):
        if isinstance(d, dict) and isinstance(d.get('id'), str):
            known_ids.add(d['id'])
    document_index = {d.get('id'):d for d in docs if isinstance(d,dict) and isinstance(d.get('id'),str)}
    file_hashes: dict[str,str] = {}
    if source_root is not None:
        for i,d in enumerate(docs):
            if not isinstance(d,dict) or d.get('status')=='missing':
                continue
            path=safe_file(source_root,d.get('source_path'))
            if path is None:
                issue('source_file_unavailable','File not available within approved source root',f'$.documents[{i}].source_path')
                continue
            real=file_digest(path)
            file_hashes[d.get('id')]=real
            claimed=d.get('sha256')
            if not isinstance(claimed,str) or real != claimed.lower():
                issue('source_hash_mismatch','Recorded digest differs from original file contents',f'$.documents[{i}].sha256')
    full_docs = 0
    for i, d in enumerate(docs):
        p = f'$.documents[{i}]'
        if not isinstance(d, dict):
            issue('document_invalid', 'Document must be an object', p)
            continue
        did = d.get('id')
        if not _present(did) or not isinstance(did, str):
            issue('document_id', 'Every document needs a unique nonempty ID', p+'.id')
        elif did in ids:
            issue('document_duplicate_id', f'Document ID {did} reused', p+'.id')
        else:
            ids.add(did)
        if not _present(d.get('name')):
            issue('document_name','Original filename/name required',p+'.name')
        status = d.get('status')
        if status not in DOCUMENT_STATUSES:
            issue('document_status','Invalid or missing document status',p+'.status')
            continue
        if status == 'duplicate':
            target = d.get('duplicate_of')
            canonical = document_index.get(target) if isinstance(target,str) else None
            if target == did or not canonical:
                issue('duplicate_target','Duplicate must refer to another registered document',p+'.duplicate_of')
            elif canonical.get('status') in ('duplicate','missing','superseded'):
                issue('duplicate_cycle_or_invalid_target','Duplicate must reference an original supplied nonduplicate document, not a duplicate, missing or superseded one',p+'.duplicate_of')
            h1, ht = d.get('sha256'), canonical.get('sha256') if canonical else None
            valid=lambda h:isinstance(h,str) and bool(re.fullmatch(r'[0-9a-fA-F]{64}',h))
            if not valid(h1) or not valid(ht) or h1.lower()!=ht.lower():
                issue('duplicate_unverified','Duplicate hash must equal actual registered original hash',p)
            stated=d.get('duplicate_sha256')
            if stated is not None and (not valid(stated) or (valid(ht) and stated.lower()!=ht.lower())):
                issue('duplicate_claim_conflict','Legacy duplicate_sha256 contradicts canonical original',p+'.duplicate_sha256')
            if source_root is None:
                issue('duplicate_file_check_not_run','Actual source files not verified: supply --source-root to check duplicate bytes',p)
            elif did in file_hashes and target in file_hashes and file_hashes[did]!=file_hashes[target]:
                issue('duplicate_bytes_mismatch','Original and claimed duplicate differ on disk',p)
            continue
        if status == 'missing':
            if not _present(d.get('reason')):
                issue('missing_instrument','Missing document needs reason and action',p+'.reason')
            issue('missing_source','Required/referred document not supplied',p)
            continue
        if status in ('partial','unreadable','unassessed','superseded'):
            issue('unreviewed_source',f'Source status {status} does not support a complete review',p)
            continue
        pages = d.get('total_pages')
        covered = d.get('reviewed_pages')
        if not isinstance(pages,int) or isinstance(pages,bool) or pages<1:
            issue('page_count','Verified positive page count required',p+'.total_pages')
            continue
        if not isinstance(covered,list) or any(not isinstance(x,int) or isinstance(x,bool) for x in covered):
            issue('page_coverage','Reviewed pages must be a list of page numbers',p+'.reviewed_pages')
            continue
        if len(set(covered)) != len(covered) or any(x<1 or x>pages for x in covered):
            issue('page_range','Reviewed pages contain duplicates or out-of-range pages',p+'.reviewed_pages')
        omitted = sorted(set(range(1,pages+1))-set(covered))
        if omitted:
            issue('pages_unreviewed',f'Unreviewed pages: {omitted}',p+'.reviewed_pages')
        visual_required = d.get('visual_pages_required',[])
        visual_reviewed = d.get('visual_pages_reviewed',[])
        if not isinstance(visual_required,list) or not isinstance(visual_reviewed,list):
            issue('visual_register','Visual page registers must be arrays',p)
        elif set(visual_required)-set(visual_reviewed):
            issue('visual_unchecked',f'Visual pages not checked: {sorted(set(visual_required)-set(visual_reviewed))}',p)
        if not omitted and isinstance(visual_required,list) and isinstance(visual_reviewed,list) and not(set(visual_required)-set(visual_reviewed)):
            full_docs += 1
        if not _present(d.get('source_locator')):
            issue('source_locator','Source or upload reference required',p+'.source_locator')

    findings = record.get('findings')
    if not isinstance(findings,list) or not findings:
        issue('findings_register','Register all material findings; no empty register', '$.findings')
        findings = []
    finding_ids: set[str] = set()
    for i,f in enumerate(findings):
        p=f'$.findings[{i}]'
        if not isinstance(f,dict):
            issue('finding_invalid','Finding must be an object',p)
            continue
        fid=f.get('id')
        if not _present(fid) or fid in finding_ids:
            issue('finding_id','Missing or repeated finding ID',p+'.id')
        else: finding_ids.add(fid)
        risk=f.get('risk')
        if risk not in RISK_LEVELS:
            issue('risk_level','Finding requires risk level R0-R4',p+'.risk')
        if f.get('document_id') not in known_ids:
            issue('finding_source','Finding document_id not in register',p+'.document_id')
        for k in ('locator','fact','report_section','action'):
            if not _present(f.get(k)):
                issue('finding_field',f'Finding needs {k}',p+'.'+k)
        if risk in ('R2','R3','R4') or f.get('material') is True or f.get('is_deadline_or_payment') is True:
            if request_email is True and not (_present(f.get('email_location')) or _present(f.get('attachment_location'))):
                issue('email_omission','Material issue/payment/deadline has no email or referenced schedule mapping',p+'.email_location')
            if not _present(f.get('enquiry_or_resolution')):
                issue('missing_action','Material finding must have a tracked enquiry/resolution',p+'.enquiry_or_resolution')
        if f.get('evidence_status') not in ('documented','corroborated','unverified','disputed'):
            issue('evidence_status','Finding requires evidence status',p+'.evidence_status')
        if f.get('evidence_status') in ('unverified','disputed'):
            if not _present(f.get('limitation')):
                issue('uncertain_fact','Unverified/disputed finding requires an explicit limitation',p+'.limitation')
            if risk in ('R2','R3','R4') or f.get('material') is True:
                issue('unverified_material_finding','Material disputed/unverified issue prevents a complete assessment',p+'.evidence_status')

    sections=record.get('report_sections')
    if not isinstance(sections,dict):
        issue('report_sections','Report sections mapping is required', '$.report_sections')
        sections={}
    for k in REQUIRED_REPORT_SECTIONS+(('email',) if request_email else ()):
        if not _present(sections.get(k)):
            issue('report_omission',f'Missing report section {k}',f'$.report_sections.{k}')

    contract=record.get('contract_terms')
    if kind=='auction':
        if not isinstance(contract,dict):
            issue('contract_schedule','Mandatory auction contract schedule missing', '$.contract_terms')
            contract={}
        for topic in AUCTION_CONTRACT_TOPICS:
            c=contract.get(topic)
            if not isinstance(c,dict):
                issue('contract_term_missing',f'Contract topic {topic} unaccounted for',f'$.contract_terms.{topic}')
                continue
            status=c.get('status')
            if status not in TERM_STATUSES:
                issue('contract_term_status',f'{topic}: status must be evidenced/not_applicable/unverified',f'$.contract_terms.{topic}.status')
            if status=='evidenced' and not all(_present(c.get(x)) for x in ('value','document_id','locator')):
                issue('contract_term_evidence',f'{topic}: value, document_id and page/condition locator required',f'$.contract_terms.{topic}')
            if status=='not_applicable' and not _present(c.get('reason')):
                issue('na_reason',f'{topic}: explain non-applicability',f'$.contract_terms.{topic}.reason')
            if status=='unverified':
                issue('unverified_contract_term',f'{topic}: operative term unverified',f'$.contract_terms.{topic}')
                if not _present(c.get('action')):
                    issue('unverified_contract_action',f'{topic}: state outstanding enquiry',f'$.contract_terms.{topic}.action')
            if status=='evidenced' and request_email is True and topic in MANDATORY_EMAIL_TOPICS:
                if not (_present(c.get('email_location')) or _present(c.get('attachment_location'))):
                    issue('contract_email_omission',f'{topic}: material contractual topic absent from email or referenced schedule',f'$.contract_terms.{topic}.email_location')
            if status=='evidenced' and c.get('document_id') not in known_ids:
                issue('contract_source',f'{topic}: document not in inventory',f'$.contract_terms.{topic}.document_id')

    deadlines=record.get('deadline_calculations')
    if kind=='auction' and not isinstance(deadlines,list):
        issue('deadline_schedule','Auction requires explicit deadline calculations or limitation record', '$.deadline_calculations')
        deadlines=[]
    elif deadlines is None:
        deadlines=[]
    elif not isinstance(deadlines,list):
        issue('deadline_schedule','deadline_calculations must be an array', '$.deadline_calculations')
        deadlines=[]
    if kind=='auction':
        possibilities=record.get('possible_trigger_dates')
        if not isinstance(possibilities,list) or not possibilities or any(_iso(x) is None for x in possibilities):
            issue('trigger_scenarios','Auction needs every possible contract trigger as ISO date or must remain provisional', '$.possible_trigger_dates')
            possibilities=[]
        if len(set(possibilities))!=len(possibilities):
            issue('trigger_duplicates','Repeated potential trigger dates', '$.possible_trigger_dates')
        examined={cl.get('trigger_date') for cl in deadlines if isinstance(cl,dict)}
        for possible in possibilities:
            if possible not in examined:
                issue('trigger_missing',f'No completion calculation scenario for {possible}', '$.deadline_calculations')
    if kind=='auction' and not deadlines:
        issue('deadline_absent','No completion/deadline calculation scenarios recorded', '$.deadline_calculations')
    for i,cl in enumerate(deadlines):
        p=f'$.deadline_calculations[{i}]'
        if not isinstance(cl,dict):
            issue('deadline_invalid','Deadline scenario must be an object',p)
            continue
        start=_iso(cl.get('trigger_date'))
        n=cl.get('business_days')
        got=_iso(cl.get('calculated_date'))
        if not start or not got or not isinstance(n,int) or isinstance(n,bool) or n<1:
            issue('deadline_fields','Valid ISO trigger, business_days, calculated_date required',p)
            continue
        if cl.get('counting_convention')!='exclusive_start':
            issue('counting_unverified','Exclusive-start method required for this calculator; other conventions must be independently assessed',p)
            continue
        if not cl.get('verified_holiday_source'):
            issue('holidays_unverified','Explicit independently checked bank-holiday source reference required',p)
        raw_holidays=cl.get('excluded_bank_holidays')
        if not isinstance(raw_holidays,list) or any(_iso(x) is None for x in raw_holidays):
            issue('holiday_list','Bank holidays must be ISO date list, including explicit empty list if none',p)
            continue
        try:
            expected=add_business_days(start,n,{_iso(x) for x in raw_holidays})
        except ValueError:
            issue('deadline_fields','Business day calculation outside supported range',p)
            continue
        if expected != got:
            issue('deadline_mismatch',f'Expected {expected.isoformat()}, got {got.isoformat()}',p+'.calculated_date')
        if not _present(cl.get('contract_locator')):
            issue('deadline_source','Cite operative contract provision',p+'.contract_locator')
        if cl.get('confirmed') is True and not cl.get('trigger_confirmed'):
            issue('unconfirmed_trigger','Cannot claim a firm completion date without evidenced trigger',p+'.confirmed')

    financial_checks=record.get('financial_checks',[])
    if not isinstance(financial_checks,list):
        issue('finance_checks','Financial checks must be an array', '$.financial_checks')
        financial_checks=[]
    for i,fc in enumerate(financial_checks):
        p=f'$.financial_checks[{i}]'
        if not isinstance(fc,dict):
            issue('finance_check_invalid','Financial check must be an object',p)
            continue
        try:
            values=fc['amounts']
            if not isinstance(values,list) or not values:
                raise ValueError('amounts requires nonempty list')
            decimal_values=[]
            for v in values:
                if not isinstance(v,str):
                    raise ValueError('amounts must be decimal strings')
                dv=Decimal(v)
                if not dv.is_finite():
                    raise ValueError('amounts must be finite')
                decimal_values.append(dv)
            expected=Decimal(fc['expected_total'])
            if not expected.is_finite():
                raise ValueError('expected total must be finite')
            actual=sum(decimal_values,Decimal('0'))
            if actual!=expected:
                issue('finance_mismatch',f'Exact decimal reconciliation expected {actual}, recorded {expected}',p+'.expected_total')
            if not _present(fc.get('source_locator')):
                issue('finance_source','Financial reconciliation needs source locator',p+'.source_locator')
        except (KeyError,TypeError,InvalidOperation,ValueError) as exc:
            issue('finance_check_invalid',f'Invalid financial reconciliation: {exc}',p)

    # Cross-document dates: only source-supported dates supplied by the reviewer.
    sensitive=record.get('time_sensitive_documents', [])
    if not isinstance(sensitive,list):
        issue('time_sensitive_invalid','time_sensitive_documents must be a list', '$.time_sensitive_documents')
        sensitive=[]
    for i,item in enumerate(sensitive):
        p=f'$.time_sensitive_documents[{i}]'
        if not isinstance(item,dict):
            issue('time_sensitive_invalid','Time-sensitive entry must be object',p)
            continue
        if item.get('document_id') not in known_ids:
            issue('time_sensitive_source','Expiry evidence needs document ID',p+'.document_id')
        expiry=_iso(item.get('expires_on'))
        if expiry is None or not _present(item.get('locator')):
            issue('expiry_evidence_missing','Provide evidenced ISO expiry date and original page/locator',p)
            continue
        for j,cl in enumerate(deadlines):
            if not isinstance(cl,dict): continue
            completion=_iso(cl.get('calculated_date'))
            if completion and expiry <= completion:
                if item.get('resolution')!='verified_resolved':
                    issue('expiry_before_completion',f'{item.get("type","Document")} expires {expiry.isoformat()} on/before calculated completion {completion.isoformat()}; investigate renewal or legal effect',p)
                elif not _present(item.get('resolution_evidence')):
                    issue('expiry_resolution_unsupported','Resolved expiry requires documentary evidence',p+'.resolution_evidence')

    # Presence of multiple individual EPCs should prompt an explicit property-unit reconciliation.
    unique_epc=[d for d in docs if isinstance(d,dict) and d.get('status') not in ('duplicate','missing','superseded')
                and (d.get('document_type')=='epc' or re.search(r'(?i)(\bepc\b|energy performance certificate)',str(d.get('name',''))))]
    if unique_epc:
        for d in unique_epc:
            if not any(isinstance(x,dict) and x.get('document_id')==d.get('id') and x.get('type')=='epc' for x in sensitive):
                issue('epc_expiry_not_reconciled',f'EPC {d.get("id")} missing from time-sensitive document register', '$.time_sensitive_documents')
    if len(unique_epc)>1 and record.get('multi_unit_site') is not True and not _present(record.get('multi_unit_explanation')):
        issue('multi_unit_review_needed','Several individual EPCs require unit-by-unit review or a documented reason why not', '$.multi_unit_site')

    # Multi-unit matrix: per-unit proof, not an EPC count asserted for the entire site.
    multi=record.get('multi_unit_site',False)
    if not isinstance(multi,bool):
        issue('multi_unit_flag','multi_unit_site must be Boolean', '$.multi_unit_site')
    if multi is True:
        ur=record.get('unit_register',{})
        if not isinstance(ur,dict):
            issue('unit_register','Multi-unit site requires unit_register', '$.unit_register')
            ur={}
        expected=ur.get('expected_units',[])
        entries=ur.get('entries',[])
        if not isinstance(expected,list) or not expected or any(not isinstance(x,str) or not x.strip() for x in expected) or len(expected)!=len(set(expected)):
            issue('expected_units','Enter independently evidenced unique unit identifiers', '$.unit_register.expected_units')
            expected=[]
        if not isinstance(entries,list):
            issue('unit_entries','Unit entries must be a list', '$.unit_register.entries')
            entries=[]
        seen=set()
        fields=('epc','occupation','title_or_lease','planning','drainage')
        for j,u in enumerate(entries):
            p=f'$.unit_register.entries[{j}]'
            if not isinstance(u,dict):
                issue('unit_invalid','Unit entry must be object',p);continue
            ident=u.get('unit')
            if not isinstance(ident,str) or ident in seen or ident not in expected:
                issue('unit_unexpected_or_duplicate','Unit is absent from expected list or repeated',p+'.unit')
            else: seen.add(ident)
            for field in fields:
                coverage=u.get(field)
                if not isinstance(coverage,dict) or coverage.get('status') not in ('evidenced','not_applicable','missing','unverified'):
                    issue('unit_coverage_missing',f'Unit {ident}: {field} needs status and evidence',p+'.'+field);continue
                if coverage['status']=='evidenced':
                    src=coverage.get('document_ids',[])
                    if not isinstance(src,list) or not src or any(x not in known_ids for x in src):
                        issue('unit_evidence_missing',f'Unit {ident}: {field} source ID missing',p+'.'+field)
                elif coverage['status']=='not_applicable':
                    if not _present(coverage.get('reason')):
                        issue('unit_na_missing_reason',f'Unit {ident}: {field} needs reason',p+'.'+field)
                else:
                    issue('unit_unverified',f'Unit {ident}: {field} remains {coverage["status"]}',p+'.'+field)
        for missing in set(expected)-seen:
            issue('unit_missing',f'Unit {missing} absent from reconciliation', '$.unit_register.entries')

    # Validate textual presence in the actual draft and the referenced schedule.
    # Mere pointers in a JSON record are not proof that the final artifact contains a finding.
    if request_email is True:
        artifacts=record.get('report_artifacts')
        if not isinstance(artifacts,dict) or not _present(artifacts.get('email_text')):
            issue('email_artifact_missing','Provide actual current email_text for independent crosswalk', '$.report_artifacts.email_text')
        else:
            email=artifacts['email_text']
            schedule=artifacts.get('schedule_text') or ''
            title=artifacts.get('schedule_title') or ''
            if schedule and (not title or title not in email):
                issue('schedule_not_referenced','Email must identify the exact attached schedule title', '$.report_artifacts.schedule_title')
            for i,f in enumerate(findings):
                if not isinstance(f,dict):continue
                material=f.get('risk') in ('R2','R3','R4') or f.get('material') is True or f.get('is_deadline_or_payment') is True
                if not material:continue
                marker='['+str(f.get('id',''))+']'
                assertion=f.get('artifact_excerpt') or f.get('fact')
                if not (_substantive_anchor(email,marker,assertion) or (schedule and _substantive_anchor(schedule,marker,assertion))):
                    issue('finding_not_in_actual_artifact',f'Material finding {marker} and a substantive matching passage absent from email/schedule',f'$.findings[{i}]')
            if kind=='auction':
                for topic in MANDATORY_EMAIL_TOPICS:
                    c=contract.get(topic)
                    if isinstance(c,dict) and c.get('status')=='evidenced':
                        marker='[CT:'+topic+']'
                        assertion=c.get('artifact_excerpt') or c.get('value')
                        if not (_substantive_anchor(email,marker,assertion) or (schedule and _substantive_anchor(schedule,marker,assertion))):
                            issue('contract_not_in_actual_artifact',f'Contract term {topic} and matching substance absent from actual email/schedule',f'$.contract_terms.{topic}')

    exceptions=record.get('limitations')
    if not isinstance(exceptions,list):
        issue('limitations_register','Explicit limitations list required (may be empty)', '$.limitations')
    if record.get('validation_execution') not in ('local_python','host_python'):
        issue('execution_evidence','Specify real local_python or host_python execution; never claim validation ran without it','$.validation_execution')

    errs=[e for e in errors if e['severity']=='error']
    result={
        'validator_version':VERSION,
        'status':'PREPARED FOR SUPERVISING SOLICITOR REVIEW' if not errs else 'INCOMPLETE / PROVISIONAL',
        'complete':not bool(errs),
        'error_count':len(errs),
        'errors':errors,
        'summary':{'registered_documents':len(docs),'fully_covered_documents':full_docs,'findings':len(findings),'deadline_scenarios':len(deadlines)},
        'disclaimer':'Deterministic record-validation only; does not verify original legal documents, legal accuracy, or authorise exchange/completion.'
    }
    return result


def main(argv: list[str] | None = None) -> int:
    parser=argparse.ArgumentParser(description='Validate a documented legal pack review against pre-delivery completeness checks.')
    parser.add_argument('--version',action='version',version=f'%(prog)s {__version__}')
    parser.add_argument('record', help='JSON evidence-linked review record in authorised private storage')
    parser.add_argument('--output',help='Optional JSON result output file in approved private storage')
    parser.add_argument('--source-root',help='Approved local directory containing original source files; verifies SHA-256 and duplicate integrity')
    parser.add_argument('--generate-schedule',help='Output a draft material findings schedule built from the record; no legal fact-checking')
    args=parser.parse_args(argv)
    try:
        with Path(args.record).open(encoding='utf-8') as f:
            data=json.load(f)
        out=validate(data,source_root=Path(args.source_root) if args.source_root else None)
        if args.generate_schedule:
            Path(args.generate_schedule).write_text(generate_schedule(data)+'\n',encoding='utf-8')
    except (OSError,ValueError,json.JSONDecodeError) as exc:
        print(json.dumps({'status':'INCOMPLETE','complete':False,'errors':[{'code':'input_error','message':str(exc)}]},indent=2))
        return 2
    payload=json.dumps(out,indent=2,ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(payload+'\n',encoding='utf-8')
    print(payload)
    return 0 if out['complete'] else 1


if __name__=='__main__':
    sys.exit(main())
