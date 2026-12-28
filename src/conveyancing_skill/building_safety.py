"""No-network building-safety preflight. Inputs are assertions, never verified evidence."""
from __future__ import annotations
import argparse
import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from . import __version__

QUALIFYING_DATE = date(2022, 2, 14)
SOURCE = 'https://www.legislation.gov.uk/uksi/2022/859/regulation/6'
DISCLAIMER = ('PROVISIONAL: mechanical calculations and evidence prompts only. Confirm operative England law, '
              'receipt, notice validity, actual evidence, instructions, and qualified solicitor review. '
              'Not authority to execute, serve, certify or accept liability.')


def _date(value, field):
    if value is None or value == '':
        return None
    if not isinstance(value, str):
        raise ValueError(f'{field}: ISO date required')
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f'{field}: use YYYY-MM-DD')
    return parsed


def _ref(value):
    return isinstance(value, str) and bool(value.strip())


def _flag(value, field):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field}: true, false or null required')
    return value


def _number(value, field):
    if value is None or isinstance(value, bool):
        raise ValueError(f'{field}: explicit nonnegative number required')
    try:
        n = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f'{field}: invalid number') from exc
    if not n.is_finite() or n < 0 or n > Decimal('100000000000000'):
        raise ValueError(f'{field}: invalid nonnegative number')
    return n


def notice_dates(n: dict, as_of: str):
    """Use stated reply date; no presumed receipt, service or further agreement."""
    if not isinstance(n, dict):
        raise ValueError('notice must be an object')
    now = _date(as_of, 'as_of')
    if now is None:
        raise ValueError('as_of required')
    issue = _date(n.get('issue_date'), 'issue_date')
    received = _date(n.get('received_date'), 'received_date')
    reply = _date(n.get('reply_date'), 'reply_date')
    request = _date(n.get('statutory_request_received_date'), 'statutory_request_received_date')
    proposed = _date(n.get('further_requested_date'), 'further_requested_date')
    agreed = _date(n.get('further_agreed_date'), 'further_agreed_date')
    confirmed_on = _date(n.get('further_agreement_date'), 'further_agreement_date')
    response = _date(n.get('compliant_response_received_date'), 'compliant_response_received_date')
    reminder = _date(n.get('reminder_received_date'), 'reminder_received_date')
    phone = _flag(n.get('landlord_has_phone'), 'landlord_has_phone')
    phone_call = _flag(n.get('reminder_phone_call_evidenced'), 'reminder_phone_call_evidenced')
    email_held = _flag(n.get('landlord_has_provided_email'), 'landlord_has_provided_email')
    email_served = _flag(n.get('email_service_evidenced'), 'email_service_evidenced')
    post_served = _flag(n.get('postal_or_hand_service_evidenced'), 'postal_or_hand_service_evidenced')
    issues = []
    if not reply or not _ref(n.get('notice_ref')):
        issues.append('NOTICE_OR_REPLY_DATE_UNEVIDENCED')
    if not received or not _ref(n.get('receipt_ref')):
        issues.append('ACTUAL_RECEIPT_UNEVIDENCED')
    if issue and received and issue > received:
        issues.append('ISSUE_RECEIPT_CONFLICT')
    if received and received > now:
        issues.append('RECEIPT_IN_FUTURE')
    if not post_served:
        issues.append('POSTAL_OR_HAND_SERVICE_UNCONFIRMED')
    if email_held is None or (email_held and not email_served):
        issues.append('EMAIL_SERVICE_REVIEW')
    for field in ('prescribed_form_enclosed', 'notice_content_reviewed', 'trigger_reviewed', 'previous_certificate_reviewed'):
        if _flag(n.get(field), field) is not True:
            issues.append(field.upper()+'_UNCONFIRMED')
    earliest = received + timedelta(days=56) if received else None
    if earliest and reply and reply < earliest:
        issues.append('REPLY_BEFORE_EIGHT_WEEK_MINIMUM')
    if reply and issue and reply < issue:
        issues.append('REPLY_BEFORE_ISSUE')
    checkpoint = reply - timedelta(days=14) if reply else None
    reminder_due = reply - timedelta(days=7) if reply else None
    response_evidenced = bool(response and response <= now and _ref(n.get('response_ref')))
    if response and not response_evidenced:
        issues.append('RESPONSE_RECEIPT_UNPROVEN')
    if checkpoint and now >= checkpoint and not (response_evidenced and response <= checkpoint):
        if now >= reminder_due and not (reminder and checkpoint <= reminder <= reminder_due and _ref(n.get('reminder_ref'))):
            issues.append('STATUTORY_REMINDER_EVIDENCE_MISSING_OR_LATE')
        if now >= reminder_due and phone is not False and phone_call is not True:
            issues.append('REMINDER_PHONE_EVIDENCE_REVIEW')
    statutory_possible = reply + timedelta(days=28) if reply else None
    timely = bool(request and reply and request < reply and request <= now and
                  (received is None or request >= received) and (issue is None or request >= issue) and
                  _ref(n.get('notice_ref')) and _ref(n.get('statutory_request_ref')))
    if request and not timely:
        issues.append('STATUTORY_REQUEST_NOT_PROVEN_TIMELY')
    effective = statutory_possible if timely else reply
    # Further agreed date is separate; an unsupported request cannot replace a deadline.
    further_valid = bool(agreed and confirmed_on and confirmed_on <= now and effective and agreed >= effective
                         and _ref(n.get('further_agreement_ref')) and _flag(n.get('agreement_reviewed_by_solicitor'), 'agreement_reviewed_by_solicitor') is True)
    if further_valid and (confirmed_on >= effective or (issue and confirmed_on < issue)):
        further_valid = False
        issues.append('LATE_AGREEMENT_REQUIRES_REVIEW')
    if further_valid:
        effective = agreed
    elif agreed or proposed:
        issues.append('FURTHER_EXTENSION_NOT_CONFIRMED')
    if response_evidenced and effective and response > effective:
        issues.append('LATE_RESPONSE_REVIEW')
    if effective and now > effective and not response_evidenced:
        issues.append('DEADLINE_PASSED_URGENT_REVIEW')
    elif effective and effective - now <= timedelta(days=3) and not response_evidenced:
        issues.append('IMMINENT_DEADLINE_URGENT_REVIEW')
    holidays = {_date(x, 'holiday') for x in n.get('confirmed_holidays', [])}
    internal = effective
    while internal and (internal.weekday() >= 5 or internal in holidays):
        internal -= timedelta(days=1)
    def iso(d): return d.isoformat() if d else None
    return {'as_of':iso(now),'issue_date':iso(issue),'actual_receipt_date':iso(received),
            'minimum_reply_date_if_receipt_correct':iso(earliest),'stated_reply_date':iso(reply),
            'no_reply_checkpoint':iso(checkpoint),'reminder_deadline':iso(reminder_due),
            'statutory_extended_date_if_timely':iso(statutory_possible),'timely_request_evidenced':timely,
            'further_requested_date':iso(proposed),'further_agreed_date_recorded':iso(agreed),
            'further_agreement_reviewed':further_valid,'protective_diary_date':iso(effective),
            'internal_working_day_target':iso(internal),'response_received_date':iso(response),
            'issues':issues,'notice_validity':'UNDETERMINED','source':SOURCE,'disclaimer':DISCLAIMER}


def historical_review(h: dict):
    """Historical facts only. Never infer portfolio from current ownership or price."""
    if not isinstance(h, dict):
        raise ValueError('history must be an object')
    issues = []
    acquisition = _date(h.get('current_acquisition_date'), 'current_acquisition_date')
    if not _ref(h.get('historical_tenant_ref')):
        issues.append('HISTORICAL_TENANT_UNEVIDENCED')
    if not _ref(h.get('current_tenant_ref')):
        issues.append('CURRENT_TENANT_UNEVIDENCED')
    existing = _flag(h.get('prior_certificate_exists'), 'prior_certificate_exists')
    if existing is True and not _ref(h.get('prior_certificate_ref')):
        issues.append('PRIOR_CERTIFICATE_UNEVIDENCED')
    if existing is None:
        issues.append('CHECK_EXISTING_CERTIFICATE_FIRST')
    for key in ('relevant_building','long_single_dwelling_lease','service_charge_liability','original_grant_before_cutoff','superior_or_replacement_reviewed'):
        if _flag(h.get(key), key) is not True or not _ref(h.get(key+'_ref')):
            issues.append(key.upper()+'_REVIEW')
    principal = _flag(h.get('historical_principal_home'), 'historical_principal_home')
    corporate = _flag(h.get('historical_tenant_company'), 'historical_tenant_company')
    other = h.get('historical_other_uk_dwellings')
    if other is not None and (type(other) is not int or other < 0):
        raise ValueError('historical_other_uk_dwellings must be nonnegative integer or null')
    if corporate and principal:
        issues.append('COMPANY_PRINCIPAL_HOME_CONFLICT')
    home_supported = principal is True and corporate is False and _ref(h.get('principal_home_ref'))
    count_supported = other is not None and _ref(h.get('ownership_count_ref'))
    historical_limb = 'UNDETERMINED'
    if _ref(h.get('historical_tenant_ref')):
        if home_supported or (count_supported and other <= 2):
            historical_limb = 'POTENTIALLY_SATISFIED_ON_INPUTS'
        elif principal is False and count_supported and other > 2:
            historical_limb = 'POTENTIALLY_NOT_SATISFIED_ON_INPUTS'
    if corporate and principal:
        historical_limb = 'UNDETERMINED'
    if historical_limb == 'UNDETERMINED':
        issues.append('HISTORICAL_OWNERSHIP_CRITERIA_UNRESOLVED')
    sale = _date(h.get('last_open_market_sale_date'), 'last_open_market_sale_date')
    price = h.get('historical_sale_price')
    no_sale = _flag(h.get('no_pre_cutoff_sale'), 'no_pre_cutoff_sale')
    if sale and sale >= QUALIFYING_DATE:
        issues.append('POST_CUTOFF_PRICE_NOT_ACCEPTABLE')
    if price is not None:
        _number(price, 'historical_sale_price')
    if no_sale and (sale or price is not None):
        issues.append('SALE_HISTORY_CONFLICT')
    if not (no_sale is True and _ref(h.get('no_sale_ref'))) and not (sale and sale < QUALIFYING_DATE and price is not None and _ref(h.get('sale_date_ref')) and _ref(h.get('sale_price_ref'))):
        issues.append('HISTORICAL_SALE_OR_SUBSTITUTE_VALUE_REVIEW')
    share = _flag(h.get('historical_shared_ownership'), 'historical_shared_ownership')
    percent = h.get('historical_share_percent')
    if percent is not None and not 0 < _number(percent, 'historical_share_percent') <= 100:
        raise ValueError('historical_share_percent must exceed 0 and not exceed 100')
    if share is False and percent is not None and _number(percent, 'historical_share_percent') != 100:
        issues.append('SHARED_OWNERSHIP_CONFLICT')
    if share is None or not _ref(h.get('shared_ownership_ref')) or (share and percent is None):
        issues.append('HISTORICAL_SHARED_OWNERSHIP_REVIEW')
    if _flag(h.get('current_tenant_company'), 'current_tenant_company') and not _ref(h.get('company_execution_authority_ref')):
        issues.append('CORPORATE_EXECUTION_AUTHORITY_REQUIRED')
    for key in ('official_form_version_ref','execution_review_ref','landlord_certificate_ref'):
        if not _ref(h.get(key)):
            issues.append(key.upper()+'_MISSING')
    return {'qualifying_time':QUALIFYING_DATE.isoformat(),'current_purchase_after_cutoff':None if acquisition is None else acquisition >= QUALIFYING_DATE,
            'historical_ownership_limb':historical_limb,'qualifying_lease':'UNDETERMINED / SOLICITOR REVIEW REQUIRED',
            'issues':issues,'disclaimer':DISCLAIMER}


def illustrate_statutory_value(sale_date, sale_price, *, sale_ref, basis_confirmed=False, prescribed_multiplier=None, multiplier_ref=None):
    """Illustrative reg 9 value, never infer missing sale, multiplier or shared ownership basis."""
    sold = _date(sale_date, 'sale_date')
    if basis_confirmed is not True or not _ref(sale_ref) or sold is None or sold >= QUALIFYING_DATE:
        raise ValueError('Provide evidenced last pre-qualifying-time open-market disposal and confirm valuation basis; substitute valuation requires review')
    price = _number(sale_price, 'sale_price').quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    if price <= 0:
        raise ValueError('Provide positive evidenced open-market sale price')
    if sold <= date(2020, 12, 31):
        if not _ref(multiplier_ref):
            raise ValueError('Check prescribed year multiplier against SI 2022/711 Schedule 2 and record its source')
        multiplier = _number(prescribed_multiplier, 'prescribed_multiplier')
        if multiplier <= 0:
            raise ValueError('Positive source-verified multiplier required')
    else:
        if prescribed_multiplier is not None and _number(prescribed_multiplier, 'prescribed_multiplier') != 1:
            raise ValueError('No uprating for a disposal after 31 December 2020 and before qualifying time')
        multiplier = Decimal(1)
    return {'sale_date': sold.isoformat(), 'sale_price_rounded_pounds':str(price),
            'multiplier':str(multiplier), 'illustrative_value_before_shared_ownership_adjustment':str((price*multiplier).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            'sale_ref':sale_ref,'multiplier_ref':multiplier_ref,'actual_payable':None,
            'source':'https://www.legislation.gov.uk/uksi/2022/711/regulation/9', 'disclaimer':DISCLAIMER}


def illustrate_cap(value, london, share_percent=100, *, basis_confirmed=False):
    """Para 6 permitted maximum before other restrictions; not a liability estimate."""
    if basis_confirmed is not True or type(london) is not bool:
        raise ValueError('Confirm input is illustrative statutory full-interest value and location')
    v = _number(value, 'statutory full-interest value')
    share = _number(share_percent, 'share_percent')
    if not 0 < share <= 100:
        raise ValueError('share_percent must exceed 0 and not exceed 100')
    ordinary = Decimal(100000 if v > 2000000 else 50000 if v > 1000000 else 15000 if london else 10000)
    maximum = (ordinary * share / 100).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    # Shared-ownership low-value treatment may involve a distinct valuation; avoid assuming grossed-up value is decisive.
    exemption = ('REVIEW_SHARED_OWNERSHIP_LOW_VALUE_SEPARATELY' if share != 100 else
                 'POTENTIAL_LOW_VALUE_EXEMPTION' if v < (325000 if london else 175000) else 'NOT_INDICATED_ON_INPUT')
    illustrative = Decimal('0.00') if exemption == 'POTENTIAL_LOW_VALUE_EXEMPTION' else maximum
    return {'paragraph6_permitted_maximum':str(maximum),'illustrative_max_after_simple_low_value_check':str(illustrative),
            'annual_one_tenth_illustration':str((illustrative/10).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)),
            'low_value_exemption':exemption,'actual_payable':None,'source':'https://www.legislation.gov.uk/ukpga/2022/30/schedule/8',
            'warning':'Qualifying lease, relevant defect, developer, contribution, cladding, previous charges and valuation rules need separate verified assessment. No actual liability calculated.', 'disclaimer':DISCLAIMER}


def preflight(data):
    if not isinstance(data, dict) or data.get('jurisdiction') != 'England':
        raise ValueError('England only; other jurisdictions need separate review')
    result={'status':'INCOMPLETE / PROVISIONAL','legal_sign_off':False,'disclaimer':DISCLAIMER}
    if 'notice' in data:
        result['notice']=notice_dates(data['notice'],data.get('as_of'))
    if 'history' in data:
        result['history']=historical_review(data['history'])
    if 'valuation_example' in data:
        v=data['valuation_example']
        result['valuation_example']=illustrate_statutory_value(v.get('sale_date'),v.get('sale_price'),sale_ref=v.get('sale_ref'),basis_confirmed=v.get('basis_confirmed'),prescribed_multiplier=v.get('prescribed_multiplier'),multiplier_ref=v.get('multiplier_ref'))
    if 'cap_example' in data:
        x=data['cap_example']
        result['cap_example']=illustrate_cap(x.get('full_interest_value'),x.get('greater_london'),x.get('share_percent',100),basis_confirmed=x.get('statutory_basis_confirmed'))
    if len(result)==3:
        raise ValueError('Provide notice, history, valuation_example or cap_example observations')
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description='England building safety certificate preflight, no legal sign-off')
    p.add_argument('--version',action='version',version=f'%(prog)s {__version__}')
    p.add_argument('input', help='private JSON record; no network')
    p.add_argument('--output', help='optional approved private output path')
    args=p.parse_args(argv)
    try:
        result=preflight(json.loads(Path(args.input).read_text(encoding='utf8')))
        output=json.dumps(result,ensure_ascii=False,indent=2)
        if args.output:
            if Path(args.input).resolve()==Path(args.output).resolve():
                raise ValueError('Do not overwrite source evidence')
            Path(args.output).write_text(output+'\n',encoding='utf8')
        print(output)
        return 0
    except (ValueError, TypeError, OverflowError, OSError) as exc:
        print(json.dumps({'status':'INCOMPLETE / PROVISIONAL','error':str(exc),'legal_sign_off':False}))
        return 2

if __name__=='__main__':
    raise SystemExit(main())
