"""Reproduce a private fictional workbench report. Never open a real matter here."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from conveyancing_skill.matter_intelligence import ingest_into
from conveyancing_skill.matter_store import new_matter, read_matter, write_matter
from conveyancing_skill.residential import SOURCE_TYPES, append, project, render
from conveyancing_skill.residential_routes import ROUTES


def fixture(role, code, variant):
    base = Path(__file__).resolve().parent
    core = json.loads((base / 'core.json').read_text(encoding='utf-8'))[role]
    values = json.loads((base / 'routes.json').read_text(encoding='utf-8'))[code][variant]
    registration = 'unregistered' if code in ('RP21', 'RP22') else 'registered'
    tenure = 'commonhold' if code == 'RP25' else 'leasehold' if code in ('RP08', 'RP09', 'RP14') else 'freehold'
    title = core['core_title']
    title.update(tenure=tenure, registration=registration)
    estates = title['estates']
    if registration == 'unregistered':
        core['core_chain'] = dict(estates=estates, sellers=title['sellers'], missing_links=[], plan=title['plan'])
    if tenure == 'commonhold':
        core['core_community'] = dict(estates=estates, statement_version='V1', plan=title['plan'], currency='current')
    if tenure == 'leasehold':
        core['core_lease'] = dict(estates=estates, plan=title['plan'], outstanding_consents=[])
    return dict(id='event-001', role=role, tenure=tenure, financed=True, registration=registration,
                routes=[code], observations={}), {**core, **values}


def build(folder, role, code, variant):
    matter = new_matter('DEMO-' + code, 'England', {'buyer': 'purchase', 'seller': 'sale', 'lender': 'security'}[role])
    batch, values = fixture(role, code, variant)
    for index, (field, value) in enumerate(values.items(), 1):
        if value is None:
            continue
        key = f'DOC-{index}'
        path = folder / (key + '.txt')
        path.write_text('FICTIONAL ' + field + '\n' + json.dumps(value), encoding='utf-8')
        kind = SOURCE_TYPES.get(field, ('other',))[0]
        if field == 'release_kind' and value == 'marked_paid':
            kind = 'payment_note'
        doc = ingest_into(matter, path, key, kind)['document']
        batch['observations'][field] = dict(document_id=key, locator='line 2', revision=doc['revision'],
                                            sha256=doc['sha256'], value=value)
    append(matter, batch)
    return matter


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('route', choices=ROUTES)
    parser.add_argument('role', choices=('buyer', 'seller', 'lender'))
    parser.add_argument('variant', choices=('clean', 'adverse'))
    parser.add_argument('--draft')
    args = parser.parse_args()
    if args.role not in ROUTES[args.route]['roles']:
        parser.error('Supported roles: ' + ', '.join(ROUTES[args.route]['roles']))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        file = root / 'demo.json'
        write_matter(file, build(root, args.role, args.route, args.variant), 'fictional_replay')
        report = project(read_matter(file))
        print(render(report, args.draft) if args.draft else json.dumps(report, indent=2))
