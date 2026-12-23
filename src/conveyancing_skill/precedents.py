"""Original working texts. No approval, service or execution channel."""
from datetime import date
from functools import lru_cache
import re
from string import Formatter

from .engine import load
from .matter_store import MatterError, digest

EDITION = 'g2-2'
# Product routing for the occupation and notice worksheets in the register.
LAND = {
    **dict.fromkeys(('TEN001', 'TEN002', 'TEN011', 'TEN012', 'NOT021', 'NOT022'), 'England'),
    **dict.fromkeys([f'TEN{i:03}' for i in range(26, 36)] + ['NOT025'], 'Wales'),
}
KINDS = ('letter', 'review', 'notice_intake', 'deed_intake')
FIELDS = {'value', 'type', 'document_id', 'revision', 'sha256', 'locator', 'quality', 'recorded_by', 'verification'}


def check(ok, message):
    if not ok:
        raise MatterError(message)


def plain(s):
    return isinstance(s, str) and s.isprintable() and s.strip() == s and 0 < len(s) <= 1500


def fields(text):
    names = []
    for _, key, spec, conversion in Formatter().parse(text):
        if key is None:
            continue
        check(re.fullmatch('[a-z][a-z0-9_]*', key) and not spec and not conversion, 'Invalid field expression')
        if key not in names:
            names.append(key)
    return names


@lru_cache(maxsize=1)
def library():
    from .form_delivery import register
    entries = register(include_text=False)['entries']
    result = {}
    texts = set()
    for group in ('residential', 'commercial', 'instruments'):
        for code, row in load(f'templates/library/{group}.json').items():
            check(code in entries and code not in result, 'Duplicate or unknown precedent ' + code)
            check(set(row) == {'kind', 'text', 'check'} and row['kind'] in KINDS and row['check'].strip(),
                  'Incomplete entry ' + code)
            keys = fields(row['text'])
            check(len(keys) >= 2 and row['text'] not in texts, 'Repeated or incomplete text ' + code)
            texts.add(row['text'])
            entry = entries[code]
            result[code] = dict(row, id=code, edition=EDITION, title=entry['title'], family=entry['owner'],
                                inputs=keys, jurisdiction=LAND.get(code), master=entry['candidate_master'], text_digest=digest(row),
                                batch=1 + (int(code[-3:]) - 1) // 5, review='pending',
                                exclusion='Instrument requires separate drafting or the current authorised form.'
                                if row['kind'].endswith('_intake') else None)
    check(result.keys() == entries.keys(), 'Incomplete precedent coverage')
    return result


def display(answer):
    kind, value = answer['type'], answer['value']
    if kind == 'pence' and type(value) is int:
        return ('-' if value < 0 else '') + f'£{abs(value)//100:,}.{abs(value)%100:02d}'
    if kind == 'boolean' and type(value) is bool:
        return 'Yes' if value else 'No'
    if kind == 'date' and plain(value) and date.fromisoformat(value).isoformat() == value:
        return value
    if kind == 'text' and plain(value) and value.casefold() not in ('pending', 'unknown', 'disputed', 'n/a', 'tbc', 'missing'):
        return value
    raise MatterError('Invalid field type or unresolved answer')


def prepare(matter, code, answers):
    """A private draft and provenance receipt. Suppress the whole body on any gap."""
    spec = library().get(code)
    check(spec and isinstance(answers, dict) and set(answers) <= set(spec['inputs']), 'Unknown precedent or field')
    docs = {d['document_id']: d for d in matter['documents']}
    gaps, values, refs = {}, {}, {}
    if spec['jurisdiction'] and matter['jurisdiction'] != spec['jurisdiction']:
        gaps['jurisdiction'] = f"Select a route for this matter. {code} is restricted to {spec['jurisdiction']}."
    for key in spec['inputs']:
        row = answers.get(key)
        if not isinstance(row, dict) or set(row) != FIELDS:
            gaps[key] = 'Supply the complete cited answer'
            continue
        doc = docs.get(row['document_id']) if isinstance(row['document_id'], str) else None
        if (not doc or doc.get('superseded_by') or doc.get('review_state') == 'superseded'
                or type(row['revision']) is not int or row['revision'] != doc.get('revision', 1)
                or not isinstance(row['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', row['sha256'])
                or row['sha256'] != doc.get('sha256')):
            gaps[key] = 'Cite the current physical document revision'
            continue
        if (row['verification'] != 'reviewed' or row['quality'] not in ('primary', 'corroborated')
                or not plain(row['recorded_by']) or not plain(row['locator'])):
            gaps[key] = 'Verify evidence and record the reviewer and location'
            continue
        try:
            values[key] = display(row)
        except ValueError:
            gaps[key] = 'Resolve value and type'
            continue
        refs[key] = {k: v for k, v in row.items() if k != 'value'}
    body = None if gaps else spec['text'].format_map(values)
    return dict(matter_id=matter['matter_id'], jurisdiction=matter['jurisdiction'], matter_revision=digest(matter),
                id=code, edition=EDITION, kind=spec['kind'], text_digest=spec['text_digest'], answer_digest=digest(answers),
                body=body, output_digest=digest(body) if body else None, evidence=refs, missing=gaps,
                status='blocked' if gaps else 'private_review', check=spec['check'], exclusion=spec['exclusion'],
                approved=False, external_actions=[])


def correspondence(issue, evidence):
    """Only a reviewed, explicitly shareable fact enters outward drafts."""
    check(set(issue) == {'fact', 'request', 'impact', 'internal', 'reviewed', 'shareable'}
          and all(plain(issue[k]) for k in ('fact', 'request', 'impact', 'internal'))
          and issue['reviewed'] is True and issue['shareable'] is True and plain(evidence), 'Review disclosure first')
    return dict(internal=f"{issue['internal']}\nSource: {evidence}",
                client=f"{issue['fact']} {issue['impact']} We will ask for {issue['request']}.",
                enquiry=f"Please supply {issue['request']}.",
                lender=f"{issue['fact']} Please confirm your instructions and whether you require {issue['request']}.")


def lease_comparison(heads, draft, prior=None):
    keys = ('extent', 'rent_pence', 'break_party', 'deposit_basis')
    check(all(isinstance(row, dict) for row in (heads, draft)), 'Supply heads and lease')
    issues = [k for k in keys if heads.get(k) != draft.get(k) or not plain(heads.get(k)) and k != 'rent_pence']
    rent = heads.get('rent_pence')
    check(type(rent) is int and rent >= 0, 'Rent requires exact pence')
    if type(draft.get('rent_pence')) is not int and 'rent_pence' not in issues:
        issues.append('rent_pence')
    if heads.get('extent') == 'part' and (not plain(draft.get('plan')) or draft.get('plan') != heads.get('plan')):
        issues.append('plan')
    if heads.get('deposit_basis') not in ('trust', 'landlord_ownership') and 'deposit_basis' not in issues:
        issues.append('deposit_basis')
    reopen = []
    if prior is not None and prior.get('rent_pence') != rent:
        reopen = ['rent_schedule', 'tax_review', 'client_report']
        reopen.extend(k for k in ('deposit', 'guarantee') if heads.get(k + '_rent_linked') is not False)
    return dict(issues=issues, equal_quarter_pence=rent // 4 if rent % 4 == 0 else None,
                reopen=reopen, deed_authorised=False, deposit_clause=None)


def word_review(report):
    """Create a new private review copy, without importing embedded source content."""
    from io import BytesIO
    from docx import Document
    from docx.shared import Pt
    spec = library()[report['id']]
    check(report.get('status') == 'private_review' and report.get('body')
          and report['output_digest'] == digest(report['body']) and report['text_digest'] == spec['text_digest'],
          'Rebuild the complete private draft first')
    doc = Document()
    doc.core_properties.author = ''
    doc.core_properties.comments = ''
    doc.styles['Normal'].font.name = 'Arial'
    doc.styles['Normal'].font.size = Pt(16)
    doc.add_heading(spec['title'], level=1)
    doc.add_paragraph(report['body'])
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
