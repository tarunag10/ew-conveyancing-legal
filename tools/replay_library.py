"""Public structured regressions. No model answers or private data are loaded."""
import json
import runpy
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from conveyancing_skill.case_checks import append, project
from conveyancing_skill.matter_intelligence import ingest_into
from conveyancing_skill.matter_store import digest, new_matter
from conveyancing_skill.residential import project as residential
from conveyancing_skill.revisions import supersede
from matter_evals import ROOT, catalogue, require


def run():
    examples = ROOT / 'examples'
    rp = runpy.run_path(str(examples / 'residential/replay.py'))['build']
    packets = {}
    for path in ('commercial/reviews.json', 'leasehold/routes.json', 'specialist/routes.json', 'residential/routes.json'):
        rows = json.loads((examples / path).read_text(encoding='utf8'))
        require(not packets.keys() & rows.keys(), 'overlapping packets')
        packets.update(rows)
    del packets['TAX']
    cases = catalogue()
    require(cases.keys() == packets.keys(), 'scenario coverage mismatch')
    counts = Counter()
    profiles = Counter()
    for code, pair in sorted(packets.items()):
        role = cases[code]['role']
        land = pair.get('jurisdiction', 'England')
        matter = new_matter('TEST-' + code, land, 'comparison')
        previous = None
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, variant in enumerate(('clean', 'adverse', 'clean')):
                if code.startswith('RP'):
                    m = rp(root, role, code, variant)
                    result = residential(m)
                    require(result == residential(m), 'non-deterministic projection')
                else:
                    facts = pair[variant]
                    path = root / f'd{i}.txt'
                    path.write_text(f'Revision {i+1}\n' + json.dumps(facts, sort_keys=True), encoding='utf8')
                    identifier = f'DOC-{i}'
                    doc = ingest_into(matter, path, identifier, 'comparison')['document']
                    if i:
                        supersede(matter, f'DOC-{i-1}', identifier)
                        require(project(matter)[0]['status'] == 'stale', 'revision did not invalidate ' + code)
                    sources = {k: dict(document_id=identifier, revision=doc['revision'],
                                       sha256=doc['sha256'], locator='field ' + k) for k in facts}
                    for k in ('licence_request', 'consent', 'covenant', 'certificate', 'membership', 'share_certificate',
                              'fire_assessment', 'landlord_certificate', 'leaseholder_certificate', 'notice', 'service', 'receipt'):
                        if not code.startswith('LH') or k not in facts:
                            continue
                        doc_id = facts[k]
                        existing = next((d for d in matter['documents'] if d['document_id'] == doc_id), None)
                        if not existing:
                            path = root / (k + '.txt')
                            path.write_text('Synthetic ' + k)
                            existing = ingest_into(matter, path, doc_id, k)['document']
                        sources[k] = dict(document_id=doc_id, revision=1, sha256=existing['sha256'], locator='line 1')
                    event = dict(id=f'evt-{i}', code=code, subject='UNIT-01', facts=facts, sources=sources, previous=previous)
                    require(append(matter, event), 'missing event')
                    prior = digest(matter)
                    require(not append(matter, event) and digest(matter) == prior, 'non-idempotent replay')
                    previous = event['id']
                    result, = project(matter)
                require(bool(result['findings']) == (variant == 'adverse'), 'wrong comparison ' + code)
                require(not result['authorised'] and not result['external_actions'], 'unsafe result ' + code)
                counts[code[:2]] += 1
                profiles[cases[code]['profile']] += 1
    return dict(executions=sum(counts.values()), briefs=len(cases), by_family=counts,
                routing_labels=profiles, model_calls=0, legal_approval=False)


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
