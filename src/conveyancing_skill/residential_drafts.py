"""Original residential review sheets for one role. No external actions or approvals."""
from __future__ import annotations

import unicodedata

from .matter_store import MatterError


def seller_reply_template() -> str:
    """Start a fresh reply without a channel for private seller material."""
    return """# Reply to additional enquiries

Property [insert agreed description]
Your reference [insert reference]
Enquiry number and date [insert]
Question [insert agreed wording]

Our client's reply [insert confirmed answer]
Supporting document and relevant page [insert authorised extract]
Points still under investigation [insert]
Further information expected [insert if known]
"""


def lender_question_template() -> str:
    """Keep the question separate from the internal instructions and evidence log."""
    return """# Request for written instructions about cashback

Facility [reference] · Offer [date and revision] · Condition [number]
Property and affected titles [insert] · Borrower [insert]

Please consider the summary at [document, revision and page] alongside the
cashback wording at [document, revision and page]. The proposed incentive is
[amount, payer, recipient and timing]. The stated price is [amount].

Please confirm how the cashback affects your valuation, permitted advance and
conditions for these titles. Do you require revised documents or a replacement
offer before exchange or drawdown? Please identify any further evidence required
and confirm your decision in writing for this facility and offer revision.
"""


_BUY = """## BUY007 · Buyer title report

The proposed acquisition comprises [estate, titles and included land]. Compare
the seller's identity and authority with [source]. Record [price and incentives],
[occupation], [rights and restrictions] and [effect on intended use or resale].
Identify any difference between the plan and the buyer's inspection. Obtain
instructions on [options, cost and residual risk] before treating it as resolved.

## BUY012 · Missing deed enquiry

Please supply the complete instrument referred to at [entry], including its
schedules and plan. Identify where the operative description includes the land
being sold and explain [specific discrepancy]. Keep the filing reference
separate from the land described by the deed.

## BUY010 · Historic charge evidence request

Where a charge appears, please identify the secured land and provide the
release or discharge evidence for [entry and date]. If still outstanding,
please set out the proposed arrangements and identify any necessary consent.

## BUY021 · Initial enquiries

1. Please reconcile [contract term] with [particulars or previous reply].
2. Please identify all occupiers and explain how [possession term] will be met.
3. Please address [search result and date] and provide the supporting record.
4. Please explain how [restriction] will be complied with for each title.

Check the actual replies and revised documents against each question. Record
any separate lender report, response and outstanding condition."""


_SEL = """## SEL006 · Sale contract particulars

Subject to contract. Sellers and capacity [insert]. Authority of each seller
[source]. Buyer [insert]. Property, title and extent [insert]. Price and
deposit [insert]. Contents, adjustments and title guarantee [insert].
Occupation and agreed possession terms [insert]. Proposed completion and
linked sale arrangements [insert]. Reconcile every change with instructions.

## SEL009 · Title bundle index

For each proposed attachment record [description, date and revision],
[title and relevant entry], [permitted extract] and [disclosure authority].
Check plans, filed deeds, rights, restrictions and supporting replies.
Obtain dated seller instructions on each discrepancy and any subsequent change.
Prepare any outward response on a fresh sheet. Exclude legal advice, identity
records, bank details, the ledger and redemption calculations.

## SEL021 · Seller redemption authority review

Ask each borrower whom the firm may contact, for which secured facilities,
for what purpose and until when. Record the authority and verified contact
route before requesting figures. Match the statement to the relevant charge,
title, completion date and all linked liabilities. Check shortfalls and
required consents. A payment report alone leaves discharge evidence outstanding.

Check signatories, execution method and delivery instructions independently.
Verify who will vacate, when possession can be given and the key arrangements."""


_COMPLETION = {
    'buyer': ('Compare price, deposit credited once, adjustments, tax, costs, net advance and cleared '
              'buyer contribution. Check the intended occupiers, priority and insurance arrangements.'),
    'seller': ('Separate the buyer balance from the seller ledger. Check the deposit actually held, '
               'apportionments, current redemption figures, costs, net proceeds and any deficit. '
               'Record evidence of agreed possession and authority for handover.'),
    'lender': ('Identify the lender, facility, security titles, ranking, retention and permitted net '
               'advance. Reconcile each condition and written decision against the current offer. '
               'Keep borrower instructions outside this file.'),
}
_REGISTRATION = {
    'buyer': ('Identify the applicant and responsible conveyancer. Match the transfer, tax evidence, '
              'consents and any new security to each title. Check priority and application timing.'),
    'seller': ('Identify what the buyer’s conveyancer needs for registration. Track each promised '
               'document, release and compliance certificate to delivery and independent confirmation. '
               'Record the person responsible for outstanding seller obligations.'),
    'lender': ('Match the registered lender, security instrument, title set, ranking and restrictions '
               'against the actual facility. Escalate each mismatch separately before reporting back.'),
}


def _literal(value) -> str:
    """Keep matter input inside a single Markdown code span, including hostile locators."""
    if type(value) not in (str, int) or not str(value).strip():
        raise MatterError('Missing or invalid residential draft field')
    text = ''.join(' ' if unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') else c
                   for c in str(value))
    return '`' + text.replace('`', 'ˋ') + '`'


def _registration(report: dict) -> str:
    route = {
        'registered': 'Compare the current register, plan and operative deed. Check the AP1 route, whole or part.',
        'unregistered': 'Check the title chain, gaps, land charges, original deeds and plan before selecting FR1.',
    }.get(report['registration'])
    if not route:
        raise MatterError('Registration status must be registered or unregistered')
    return '\n\n'.join([
        '## REG001 · Registration route sheet', route, _REGISTRATION[report['role']],
        'For each estate record [title or land reference], [action and owner], [evidence], '
        '[priority or deadline basis] and [date]. Check current forms, fees and any notices.',
        'Track submission, receipt, requisition, response and clearance separately. Compare the '
        'final official entries with the intended outcome. Record discrepancies, unresolved '
        'undertakings, reporting and the supervisor’s closure decision separately.',
    ])


def drafts(report: dict) -> dict[str, str]:
    """Render a private pack from an already role-filtered projection, never the raw file."""
    role = report['role']
    if not isinstance(role, str) or role not in _COMPLETION:
        raise MatterError('Select exactly one residential role')
    heading = ' · '.join(_literal(report[k]) for k in
                         ('matter_id', 'role', 'jurisdiction', 'tenure', 'registration'))
    routes = report['routes']
    heading += '\n\nRoutes ' + (', '.join(map(_literal, routes)) or '[confirm scope]')
    notes = []
    if report['tenure'] == 'leasehold':
        notes.append('Check the lease, variations, management evidence and building safety route. '
                     'Track licence, covenant, certificate, notice and receipt independently.')
    if report['tenure'] == 'commonhold':
        notes.append('Check the current community statement, unit plan and association requirements.')
    if 'RP17' in routes:
        notes.append('Confirm separate representation, restricted access and reporting authority.')
    if role == 'buyer':
        tax = {'England': 'SDLT', 'Wales': 'LTT'}.get(report['jurisdiction'])
        notes.append(f'Check the {tax} route, facts, calculation and return evidence.' if tax else
                     'Resolve the land jurisdiction before choosing the tax route.')

    sections = {}
    if role == 'buyer':
        sections['BUY'] = _BUY
    elif role == 'seller':
        sections['SEL'] = _SEL
    sections['CMP'] = '\n\n'.join([
        '## CMP005 · Client balance reconciliation', _COMPLETION[role],
        'For each item record [facility], [party], [expected pence], [actual pence], '
        '[difference] and [evidence]. Investigate every discrepancy even if totals agree.',
        '## CMP012 · Completion agenda',
        'Check execution and delivery, agreed terms, independent payment checks and authority. '
        'Keep proposed timing, actual receipts, release instructions and evidence of completion separate. '
        'Record the responsible person and confirmed time for each event.',
    ])
    sections['REG'] = _registration(report)
    if 'RP04' in routes and role != 'seller':
        target = 'BUY' if role == 'buyer' else 'CMP'
        sections[target] += ('\n\n## RP04 · Cashback comparison\n\nCompare both sources below. '
                             'Retain the discrepancy until the current evidence supports correction. '
                             'Record any revised offer and recheck conditions and figures.\n\n'
                             + lender_question_template().replace('# Request', '### Request'))

    sources = []
    for row in report['evidence']:
        key, doc, revision, locator = (_literal(row[k]) for k in ('key', 'document_id', 'revision', 'locator'))
        status = _literal(row.get('status', 'unverified'))
        sources.append(f'- {key} · {doc} · revision {revision} · {locator} · {status}')
    actions = []
    for row in report['findings']:
        identifier, stage, title, action = (_literal(row[k]) for k in ('id', 'stage', 'title', 'action'))
        keys = ', '.join(map(_literal, row.get('evidence_keys', ())))
        controls = f' Compare {keys}.' if keys else ''
        actions.append(f'- {identifier} · {stage} · {title}. Next action {action}.{controls}')
    footer = [
        '## Source references for review',
        'Only current sources are candidates for review. Obtain fresh evidence for superseded, '
        'incorrectly typed or missing material.',
        '\n'.join(sources) or 'No evidence supplied. Obtain the originals.',
        '## Open matters across stages',
        '\n'.join(actions) or 'No findings supplied. Review the underlying evidence independently.',
        'Record [verified facts and supporting reference], [risk and proposed remedy], '
        '[instructions], [owner and deadline basis], [current authority, paragraph, URL and check date] '
        'and [reviewer and decision]. Human review pending. No external action authorised.',
    ]
    return {code: '\n\n'.join([f'# {code} · Private working draft', heading, *notes, body, *footer]) + '\n'
            for code, body in sections.items()}
