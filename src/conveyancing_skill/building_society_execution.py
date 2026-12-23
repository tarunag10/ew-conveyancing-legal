"""Conservative, supervised screening of selected building society deed routes."""
from datetime import date

COMMENCEMENT = date(2027, 1, 1)


def calendar_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return parsed if parsed.isoformat() == value else None


def screen_execution(execution_date, method, signatories=(), witnessed=None, attested=None,
                     expressed=None, delivery=None, application_date=None, form=None):
    """Return review findings, never a legal clearance. application_date is not a legal trigger."""
    findings = []
    signatories = signatories or ()
    executed = calendar_date(execution_date)
    applied = calendar_date(application_date)
    if application_date is not None and applied is None:
        findings.append('application date invalid')
    if applied and executed and applied < executed:
        findings.append('application predates execution: verify chronology')
    form = form.strip().upper() if isinstance(form, str) else None
    if not isinstance(signatories, (list, tuple)) or not all(isinstance(s, str) for s in signatories):
        signatories = ()
    if executed is None:
        findings.append('execution date missing or invalid')
    if method in ('two_officers', 'witnessed_director'):
        if executed and executed < COMMENCEMENT:
            findings.append('new statutory route unavailable at execution date')
        if method == 'two_officers':
            if len(signatories) != 2 or sorted(signatories) not in (['director', 'director'], ['director', 'secretary']):
                findings.append('check two distinct authorised signatories and their capacities')
            else:
                findings.append('verify signatories are distinct and their authority')
        elif list(signatories) != ['director']:
            findings.append('check director capacity and authority')
        if method == 'witnessed_director' and (witnessed is not True or attested is not True):
            findings.append('witness and attestation not evidenced')
        if expressed is not True:
            findings.append('execution by society not expressed or not evidenced')
    elif method == 'board_receipt':
        if form not in ('DS1', 'DS3'):
            findings.append('board-authorised receipt practice is not a general deed route')
        findings.append('verify board authority and PG31 receipt/satisfaction practice')
    elif method in ('seal', 'constitution', 'attorney'):
        findings.append('verify applicable authority and formalities for existing route')
    else:
        findings.append('unknown execution method requires review')
    if delivery == 'contrary_intention':
        findings.append('contrary intention: delivery cannot be presumed; investigate')
    elif delivery == 'not_delivered':
        findings.append('delivery not established')
    elif delivery not in ('delivered', 'presumption'):
        findings.append('delivery evidence and any contrary intention require review')
    findings.append('qualified practitioner review of execution, authority and applicable evidence required')
    return {'execution_date': execution_date, 'application_date': application_date,
            'form': form, 'method': method, 'findings': findings, 'status': 'review_required', 'legal_approval': False}
