"""Offline edition index, production register and original demonstration worksheets."""
import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path

from .engine import ROOT, load
from .ap1 import WORD_SHA256
from .matter_outputs import DRAFTS


def normal(code):
    code = code.upper().strip()
    if re.fullmatch(r'CPSE[. ]?[1-7]', code):
        return 'CPSE.' + code[-1]
    return code


def catalogue():
    sources = load('knowledge/forms/COMMON_HMLR_SOURCES.json')
    cpse = load('skills/commercial-property-enquiries/references/PUBLISHER_REGISTER.json')
    rows = {}
    for row in load('knowledge/forms/catalogue.json'):
        code = normal(row['code'])
        if code in rows:
            raise ValueError('Ambiguous form code ' + code)
        source = sources.get(code, {})
        pin = WORD_SHA256 if code == 'AP1' else source.get('word', {}).get('sha256')
        rows[code] = dict(code=code, publisher=row['issuer'], title=row['official_title'],
                          aliases=[row['code']], historical=row, index_url=row.get('official_catalogue_url'),
                          url=source.get('publication') or row.get('official_form_page_url'),
                          edition=source.get('revision') or (row['version'] if pin else None),
                          checked=source.get('checked') or row.get('publisher_date_last_checked'),
                          template_sha256=pin, jurisdictions=['England'] if code.startswith(('BSA-', 'SDLT'))
                          else ['Wales'] if code.startswith('LTT') else ['England', 'Wales'])
    for form in [cpse['guidance'], *cpse['forms']]:
        code = form['code']
        entry = rows.setdefault(code, dict(code=code, historical=None, aliases=[], template_sha256=None))
        entry.update(index_url=cpse['catalogue_url'], publisher=cpse['publisher'], url=form.get('url', form.get('page')), title=form.get('purpose', code),
                     edition=form['version'], checked=cpse['listing_checked_date'], jurisdictions=cpse['jurisdiction'],
                     aliases=sorted({code, code.replace('.', ''), *entry['aliases']}))
    for item in rows.values():
        item.update(indexed=True, source_available=None, download_allowed=False, fill_supported=False,
                    original_verified=False, professional_review='pending', render_tested=False,
                    effective_from=None, effective_to=None, transition=None, role=None, transaction=None,
                    mapping_available=bool(item['template_sha256']), licence_ref=None, access='link_only',
                    storage=False, modification=False, redistribution=False, withdrawal=None)
    return rows


def resolve(code, *, publisher=None, jurisdiction=None, edition=None, operative_date=None,
            role=None, transaction=None, original=None, registry=None):
    """Resolve one record for discovery. Never infer authority from an edition label."""
    key = normal(code)
    rows = catalogue() if registry is None else registry
    if key not in rows:
        raise ValueError('Unknown form code')
    row = dict(rows[key])
    reasons = []
    if not row['url']:
        reasons.append('Direct publisher link unavailable')
    for name, supplied in [('publisher', publisher), ('edition', edition), ('role', role), ('transaction', transaction)]:
        if not supplied or row[name] != supplied:
            reasons.append('Unconfirmed or mismatched ' + name)
    if jurisdiction not in row['jurisdictions']:
        reasons.append('Jurisdiction unresolved')
    if operative_date and date.fromisoformat(operative_date).isoformat() != operative_date:
        raise ValueError('Use YYYY-MM-DD')
    if not (operative_date and row['effective_from'] and row['effective_from'] <= operative_date
            and (not row['effective_to'] or operative_date < row['effective_to']) and row['transition']):
        reasons.append('Applicability or transition unresolved')
    if original is not None:
        row['original_verified'] = hashlib.sha256(original).hexdigest() == row['template_sha256']
    if not row['original_verified']:
        reasons.append('Original absent or hash mismatch')
    if not row['modification'] or not row['licence_ref']:
        reasons.append('Permission unverified')
    reasons.append('Independent professional and mapping review required')
    return dict(row, reasons=reasons, read_only=True)


# IDs follow the production register. BUY012 is the missing deed, BUY010 the historic charge.
PACKS = {
    'RP01': ('BUY007 BUY010 BUY012 BUY021 REG001', 'instructions plan filed_transfer search offer',
             [('plan', 'filed_transfer', 'Compare operative extent with the plan, excluding wrapper references.')]),
    'RP02': ('SEL006 SEL009 SEL021', 'authority title mortgage replies discharge',
             [('mortgage', 'discharge', 'Match actual discharge evidence to the charge, independently of payment.')]),
    'CL20': ('CLS002 CLS036 CLS037 CLS054', 'heads superior_lease plan guarantee deposit',
             [('heads', 'deposit', 'Reconcile the deposit holding basis with instructions.'),
              ('plan', 'superior_lease', 'Compare the permitted extent with the part plan.')]),
    'EN07': ('TEN011 NOT022', 'jurisdiction start landlord rent notice service',
             [('notice', 'jurisdiction', 'Check the English notice route.')]),
    'WA08': ('NOT025', 'jurisdiction start landlord rent notice service',
             [('notice', 'jurisdiction', 'Check the Welsh occupation contract route.')]),
    'LN01': ('FIN016 FIN033 CMP005', 'titles offer security due_pence available_pence',
             [('titles', 'offer', 'Check all offer titles.'), ('titles', 'security', 'Check all security titles.'),
              ('due_pence', 'available_pence', 'Investigate any difference in the funding schedule.')]),
}
MASTERS = {'BUY007': 'REPORT_ON_TITLE.md', 'BUY010': 'TITLE_ENQUIRIES.md',
           'BUY012': 'TITLE_ENQUIRIES.md', 'BUY021': 'INITIAL_ENQUIRIES_MASTER_PROMPT.md',
           'REG001': 'HMLR_REGISTRATION_PREFLIGHT.md', 'SEL006': 'SELLER_FREEHOLD_SALE.md',
           'SEL009': 'DOCUMENT_REGISTER.md', 'SEL021': 'SALE_PACK_REVIEW.md',
           'CLS002': 'COMMERCIAL_LEASE_MASTER.docx', 'CLS036': 'RENT_DEPOSIT_DEED_MASTER.docx',
           'FIN016': 'LENDER_CONDITION_CHECKLIST.md', 'FIN033': 'FACILITY_REVIEW.md',
           'CMP005': 'COMPLETION_CHECKLIST.md'}


# These internal instructions do not reproduce any publisher wording.
SHEETS = {
    'BUY007': ('plan filed_transfer search offer', 'Describe the estate, rights and burdens. Explain unresolved risks, remedies and instructions needed.'),
    'BUY010': ('plan filed_transfer', 'Identify the charge entry and affected estate. Request proof of release and the final updated register.'),
    'BUY012': ('plan filed_transfer', 'Request the complete instrument, schedules and signed plan. Map the operative wording independently of the wrapper.'),
    'BUY021': ('instructions plan search', 'Number each discrepancy. Record the answer, supporting instrument, follow-up and separate determination.'),
    'REG001': ('plan filed_transfer offer', 'List each estate, application route, priority, restriction, supporting deed and acceptance evidence.'),
    'SEL006': ('authority title replies', 'Confirm seller capacity, price, included land, possession and completion instructions against the contract.'),
    'SEL009': ('title replies', 'Index each title, entry, referenced deed, plan, missing item and permitted disclosure.'),
    'SEL021': ('authority mortgage discharge', 'Identify account scope and authority. Check redemption figures, shortfall and discharge independently.'),
    'CLS002': ('heads superior_lease plan', 'Trace the demise, exclusions, retained structure, access rights and service allocation against the superior grant.'),
    'CLS036': ('heads deposit', 'Resolve who owns the money, holding arrangements, interest, withdrawals, replenishment and release.'),
    'CLS037': ('heads guarantee', 'Identify the guarantor, cap, duration, variation exposure, advice and execution route.'),
    'CLS054': ('heads superior_lease plan guarantee deposit', 'Record each change from heads, superior restrictions, commercial effect and decision owner.'),
    'TEN011': ('start landlord rent', 'Record occupation class, prior increases, existing rent period, proposed change and applicable transition.'),
    'NOT022': ('jurisdiction notice service', 'Verify the current English publisher edition and establish permitted timing and service evidence.'),
    'NOT025': ('jurisdiction start landlord notice service', 'Classify the Welsh contract and notice purpose. Obtain the prescribed Welsh edition and verify service.'),
    'FIN016': ('offer security', 'Record condition text, security scope, evidence, dependencies and written lender response separately.'),
    'FIN033': ('titles offer security', 'Compare each title, chargor, instrument, intended rank and priority against the facility.'),
    'CMP005': ('due_pence available_pence', 'Reconcile expected and actual lines per party. Escalate unmatched payees even if totals agree.'),
}


def register(include_text=True):
    assets = sorted(str(p.relative_to(ROOT)) for base in ('templates', 'skills') for p in (ROOT / base).rglob('*')
                    if p.is_file() and p.suffix.lower() in ('.md', '.docx', '.json'))
    text = (ROOT / 'docs/implementation/precedents.md').read_text(encoding='utf-8')
    rows = {}
    family = None
    for line in text.splitlines():
        if line.startswith('## '):
            family = line[3:]
        match = re.fullmatch(r'\| ([A-Z]+[0-9]{3}) \| (.+?) \|', line)
        if not match:
            continue
        key, title = match.groups()
        if key in rows:
            raise ValueError('Duplicate precedent ID')
        packs = [name for name, (codes, _, _) in PACKS.items() if key in codes.split()]
        source = 'templates/' + MASTERS[key] if key in MASTERS else None
        if source and source not in assets:
            raise ValueError('Missing candidate master ' + source)
        rows[key] = dict(title=title, owner=family, packs=packs, candidate_master=source,
                         route='review_variant' if source else 'original_worksheet' if packs else 'manual_only',
                         state='review_sheet' if packs else 'pending',
                         dependencies=sorted({field for pack in packs for field in PACKS[pack][1].split()})
                         or ['scope', 'evidence', 'rights', 'author_review'],
                         gap='Independent text and edition review outstanding' if packs else
                         'No approved intake, instrument mapping or reviewed master for this use case')
    if len(rows) != 450 or set(MASTERS) - rows.keys():
        raise ValueError('Production register requires reconciliation')
    if include_text:
        from .precedents import library
        for code, spec in library().items():
            rows[code].update(route=spec['kind'], state='private_review', dependencies=spec['inputs'],
                              text_digest=spec['text_digest'], edition=spec['edition'],
                              gap=spec['exclusion'] or 'Professional review pending')
    return dict(entries=rows, assets=assets, drafts=sorted(DRAFTS), unique_candidate_masters=len(set(MASTERS.values())))


def worksheet(pack, record):
    ids, required, checks = PACKS[pack]
    fields = required.split()
    if not isinstance(record, dict) or set(record) - set(fields):
        raise ValueError('Unexpected bundle intake')
    values, provenance, issues = {}, {}, []
    for field in fields:
        row = record.get(field)
        if not isinstance(row, dict) or set(row) != {'value', 'document_id', 'revision', 'locator'} or not (
                type(row['revision']) is int and row['revision'] > 0 and
                all(isinstance(row[k], str) and row[k].strip() for k in ('document_id', 'locator'))):
            issues.append('Supply cited ' + field)
            continue
        value = row['value']
        if field == 'start':
            try:
                valid = isinstance(value, str) and date.fromisoformat(value).isoformat() == value
            except ValueError:
                valid = False
        elif field.endswith('_pence'):
            valid = type(value) is int and value >= 0
        elif pack == 'LN01':
            valid = (isinstance(value, list) and len(value) >= 2 and
                     all(isinstance(v, str) and v.strip() for v in value) and len(set(value)) == len(value))
            if valid:
                value = sorted(value)
        else:
            valid = isinstance(value, str) and value.strip() == value and bool(value) and value.casefold() not in ('unknown', 'missing', 'pending')
        if not valid:
            issues.append('Review ' + field)
            continue
        values[field] = value
        provenance[field] = {k: row[k] for k in ('document_id', 'revision', 'locator')}
    if pack in ('EN07', 'WA08'):
        try:
            if date.fromisoformat(values.get('start', '')).isoformat() != values.get('start'):
                raise ValueError
        except ValueError:
            issues.append('Verify the agreement start date')
    if pack in ('EN07', 'WA08') and values.get('jurisdiction') != {'EN07': 'England', 'WA08': 'Wales'}[pack]:
        issues.append('Wrong jurisdiction')
    for a, b, prompt in checks:
        if (a not in values or b not in values or values[a] != values[b]
                or provenance[a] == provenance[b]):
            issues.append(prompt)
    for a, b in [('mortgage', 'discharge'), ('plan', 'filed_transfer'), ('offer', 'security')]:
        if a in provenance and b in provenance and provenance[a]['document_id'] == provenance[b]['document_id']:
            issues.append('Provide independent sources for ' + a + ' and ' + b)
    registry = register()['entries']
    sheets = {}
    for key in ids.split():
        scope, instructions = SHEETS[key]
        sheets[key] = dict(registry[key], instructions=instructions,
                           inputs={field: {'value': values.get(field), 'source': provenance.get(field)}
                                   for field in scope.split()},
                           unresolved=list(issues), reviewer=None, decision='pending')
    return dict(bundle=pack, authorisation=False, state='blocked' if issues else 'review_only',
                outputs=sheets, observations=values, evidence=provenance, issues=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('catalogue')
    sub.add_parser('register')
    lookup = sub.add_parser('lookup')
    lookup.add_argument('code')
    for name in ('publisher', 'jurisdiction', 'edition', 'operative_date', 'role', 'transaction'):
        lookup.add_argument('--' + name.replace('_', '-'))
    lookup.add_argument('--original', type=Path)
    demo = sub.add_parser('worksheet')
    demo.add_argument('pack', choices=PACKS)
    demo.add_argument('input', type=Path)
    opts = vars(parser.parse_args())
    command = opts.pop('action')
    try:
        if command == 'lookup':
            if opts['original']:
                opts['original'] = opts['original'].read_bytes()
            result = resolve(**opts)
        elif command == 'worksheet':
            from .workbench import read_json
            result = worksheet(opts['pack'], read_json(opts['input']))
        else:
            result = register() if command == 'register' else catalogue()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
