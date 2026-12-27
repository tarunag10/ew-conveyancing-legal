"""Command line entrypoint with no implicit network or irreversible legal actions."""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path
from datetime import date
from . import __version__
from .engine import ROOT, WORKFLOW_OVERRIDE_FIELDS, LegalReviewRequired, completion, forms, load, review_matter, statutory_deadline, tax_estimate, workflow
from .extract import extract_document
from .source_watch import watch
from .form_validation import validate_tr1_panel6


def _skill_errors(root: Path) -> list[str]:
    errors = []
    names: dict[str, str] = {}
    for path in sorted((root / 'skills').glob('*/SKILL.md')):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding='utf-8')
        if not text.startswith('---\n'):
            errors.append(f'Skill frontmatter missing: {rel}')
            continue
        end = text.find('\n---', 4)
        front = text[4:end] if end != -1 else ''
        fields = {}
        for line in front.splitlines():
            if ':' in line and not line.startswith((' ', '\t', '-')):
                key, value = line.split(':', 1)
                fields[key.strip()] = value.strip()
        name = fields.get('name', '').strip('"\'')
        description = fields.get('description', '').strip('"\'')
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', name):
            errors.append(f'Invalid skill name: {rel}')
        if not description:
            errors.append(f'Missing skill description: {rel}')
        elif len(description) > 1024:
            errors.append(f'Skill description too long: {rel}')
        if name and name in names:
            errors.append(f'Duplicate skill name: {name}')
        names[name] = rel
    return errors


def _manifest_errors(root: Path) -> list[str]:
    errors = []
    for rel in ('plugin.json', '.codex-plugin/plugin.json', '.claude-plugin/plugin.json',
                '.cursor-plugin/plugin.json', 'gemini-extension.json'):
        path = root / rel
        if not path.is_file():
            if rel == 'plugin.json':
                errors.append(f'Manifest missing: {rel}')
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except ValueError:
            errors.append(f'Manifest is not valid JSON: {rel}')
            continue
        if not isinstance(data, dict) or data.get('version') != __version__:
            errors.append(f'Manifest version differs from runtime version: {rel}')
    return errors


def _schema_errors(root: Path) -> list[str]:
    errors = []
    for path in sorted((root / 'schemas').glob('*.json')):
        try:
            schema = json.loads(path.read_text(encoding='utf-8'))
        except ValueError:
            errors.append(f'Invalid schema JSON: {path.name}')
            continue
        if not isinstance(schema, dict) or not str(schema.get('$schema', '')).startswith('https://json-schema.org/'):
            errors.append(f'Schema $schema missing: {path.name}')
    return errors


def validate() -> dict:
    errors=[]; warnings=[]
    expected=['SKILL.md','core/OPERATING_STANDARD.md','core/EVIDENCE_AND_RISK.md','core/SOURCE_POLICY.md','knowledge/forms/catalogue.json','knowledge/forms/TR1_PANEL6_VALIDATION.json','knowledge/legislation/source-index.json','knowledge/legislation/rules.json','knowledge/legislation/tax-rates.json','knowledge/workflows/stages.json','knowledge/workflows/profiles.json','plugin.json','skills/conveyancing-legal/SKILL.md','README.md','docs/VALIDATION_AND_LIMITATIONS.md']
    for s in expected:
        path=ROOT/s
        if not path.is_file() or not path.stat().st_size:errors.append(f'Missing or empty: {s}')
    f=load('knowledge/forms/catalogue.json'); sources=load('knowledge/legislation/source-index.json');rules=load('knowledge/legislation/rules.json');stages=load('knowledge/workflows/stages.json');profiles=load('knowledge/workflows/profiles.json')
    src_ids=[s.get('id') for s in sources]
    if any(not isinstance(x,str) or not x for x in src_ids):errors.append('Source without an ID')
    if len(src_ids)!=len(set(map(str,src_ids))):errors.append('Duplicate source IDs')
    for s in sources:
        sid=s.get('id')
        url=s.get('url')
        if not isinstance(url,str) or not url.startswith('https://'):errors.append(f'Non-HTTPS source: {sid}')
        for prop in ('authority_type','jurisdiction','last_verified_date','verification_status','scope_note'):
            if not s.get(prop): errors.append(f'Incomplete source {sid}: {prop}')
        verified=s.get('last_verified_date')
        if verified:
            try:date.fromisoformat(verified)
            except (TypeError,ValueError):errors.append(f'Invalid source date: {sid}')
    today=date.today().isoformat()
    stale=[str(s.get('id')) for s in sources if isinstance(s.get('review_by'),str) and s['review_by'] < today]
    if stale:warnings.append('Source review dates have passed: '+', '.join(stale))
    warnings.append('Registry validation checks structure only; no live legal-source or form-binary verification performed')
    tax=load('knowledge/legislation/tax-rates.json')
    reminder=tax.get('review_reminder_date') if isinstance(tax,dict) else None
    if isinstance(reminder,str) and reminder < today:
        warnings.append('Tax snapshot review reminder has passed; confirm applicable rates before reliance')
    codes=[x.get('code') for x in f]
    if len(codes)!=len(set(map(str,codes))):errors.append('Duplicate form codes')
    for x in f:
        code=x.get('code')
        for prop in ('code','official_title','issuer','purpose','official_catalogue_url','status'):
            if not x.get(prop):errors.append(f'Incomplete form {code}: {prop}')
        for prop in ('file_revision_verified','official_download_link','publisher_date_last_checked'):
            if prop not in x:errors.append(f'Incomplete form {code}: {prop}')
        if x.get('status') not in ('edition_or_provenance_requires_verification','pending_verification') and not x.get('publisher_date_last_checked'):
            errors.append(f'Publisher listing date missing for claimed-checked form: {code}')
        if x.get('file_revision_verified') and not x.get('official_download_link'):
            errors.append(f'Claimed verified version without binary link: {code}')
    rule_ids=[r.get('id') for r in rules]
    if any(not isinstance(x,str) or not x for x in rule_ids):errors.append('Rule without an ID')
    if len(rule_ids)!=len(set(map(str,rule_ids))):errors.append('Duplicate rule IDs')
    for r in rules:
        rid=r.get('id')
        for prop in ('id','authority_type','jurisdiction','effective_date','last_verified_date','verification_status'):
            if prop not in r:errors.append(f'Rule missing field: {rid}: {prop}')
        for ref in [r.get('source_id')] if r.get('source_id') else []:
            if ref not in src_ids:errors.append(f'Rule {rid} references unknown source {ref}')
    pids=[p.get('id') for p in profiles]
    if len(pids)!=len(set(map(str,pids))):errors.append('Duplicate profiles')
    stids=[x.get('id') for x in stages]
    if len(stids)!=len(set(map(str,stids))):errors.append('Duplicate stage IDs')
    for profile in profiles:
        pid=profile.get('id')
        extra=profile.get('additional_stages',[])
        if not isinstance(extra,list):
            errors.append(f'Invalid additional stages: {pid}')
        else:
            for stage in extra:
                if stage not in stids:warnings.append(f'Profile {pid} has external stage: {stage}')
        overrides=profile.get('stage_overrides', {})
        if not isinstance(overrides, dict):
            errors.append(f'Invalid stage overrides: {pid}')
            continue
        for stage_id, override in overrides.items():
            if stage_id not in stids:
                errors.append(f'Unknown override stage: {pid}: {stage_id}')
                continue
            base_stage = stages[stids.index(stage_id)]
            if not isinstance(override, dict):
                errors.append(f'Invalid stage override: {pid}: {stage_id}')
                continue
            for field, value in override.items():
                if (field not in WORKFLOW_OVERRIDE_FIELDS or not isinstance(base_stage, dict)
                        or field not in base_stage or type(value) is not type(base_stage[field])):
                    errors.append(f'Invalid stage override: {pid}: {stage_id}: {field}')
            deps=override.get('dependencies', [])
            if not isinstance(deps, list) or any(dep not in stids for dep in deps):
                errors.append(f'Unknown override dependency: {pid}: {stage_id}')
    for s in stages:
        sid=s.get('id')
        if not s.get('expected_outputs'):errors.append(f'Stage has no expected outputs: {sid}')
        deps=s.get('dependencies', [])
        if not isinstance(deps, list):
            errors.append(f'Stage dependencies must be a list: {sid}')
        else:
            for dep in deps:
                if dep not in stids:errors.append(f'Unknown stage dependency: {sid}: {dep}')
        if s.get('default_status')!='outstanding':errors.append(f'Unproven stage is marked complete: {sid}')
    raw=(ROOT/'SKILL.md').read_text(encoding='utf-8') if (ROOT/'SKILL.md').is_file() else ''
    if not raw.startswith('---\n') or '\nname: conveyancing-legal\n' not in raw:errors.append('Canonical SKILL.md frontmatter invalid')
    for rel, up in [('.agents/skills/conveyancing-legal/SKILL.md','../../../SKILL.md'),('.claude/skills/conveyancing-legal/SKILL.md','../../../SKILL.md'),('.gemini/skills/conveyancing-legal/SKILL.md','../../../SKILL.md'),('skills/conveyancing-legal/SKILL.md','../../SKILL.md')]:
        path=ROOT/rel
        if path.is_file():
            if up not in path.read_text(encoding='utf8'):
                errors.append(f'Adapter does not reference canonical skill: {rel}')
            if not (path.parent/up).resolve().samefile(ROOT/'SKILL.md'):
                errors.append(f'Adapter root reference does not resolve: {rel}')
    plugin=load('plugin.json')
    if not plugin.get('$schema','').startswith('https://agent-plugins.org/'):
        errors.append('Portable plugin manifest schema missing')
    if not (ROOT/'skills/setup/SKILL.md').is_file():errors.append('OpenAI onboarding skill missing')
    errors.extend(_skill_errors(ROOT))
    errors.extend(_manifest_errors(ROOT))
    errors.extend(_schema_errors(ROOT))
    if any(x.get('file_revision_verified') for x in f):warnings.append('Some forms marked verified; confirm binary hashes and licensing manually')
    if not errors:
        warnings.append('Automated validation does not verify individual legal propositions, signed originals, lender Part 2 or actual form file revisions')
    return {'status':'PASS' if not errors else 'FAIL','errors':errors,'warnings':warnings,'counts':{'sources':len(sources),'rules':len(rules),'forms':len(f),'stages':len(stages),'profiles':len(profiles)},'version':__version__}


def main(argv=None):
    parser=argparse.ArgumentParser(prog='conveyancing',description='Evidence-gated England & Wales conveyancing tools; not legal sign-off')
    parser.add_argument('--version',action='version',version=f'%(prog)s {__version__}')
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('validate')
    p=sub.add_parser('validate-tr1-panel6');p.add_argument('file',help='JSON object with an addresses array for one transferee')
    p=sub.add_parser('forms');p.add_argument('query')
    p=sub.add_parser('workflow');p.add_argument('profile',nargs='?');p.add_argument('--list',action='store_true');p.add_argument('--output',help='New workflow JSON path; never overwrites an existing file')
    p=sub.add_parser('export-actions');p.add_argument('file');p.add_argument('output')
    p=sub.add_parser('review');p.add_argument('file')
    p=sub.add_parser('building-society-execution');p.add_argument('file',help='JSON object with one building society execution record')
    p=sub.add_parser('completion');p.add_argument('file')
    p=sub.add_parser('sdlt-assess');p.add_argument('file')
    p=sub.add_parser('tax-estimate');p.add_argument('--jurisdiction',choices=['england','wales'],required=True);p.add_argument('--price',required=True);p.add_argument('--as-of',required=True);p.add_argument('--additional',action='store_true');p.add_argument('--acknowledge-simple',action='store_true');p.add_argument('--complexity',action='append',default=[])
    p=sub.add_parser('deadline');p.add_argument('type');p.add_argument('event_date');p.add_argument('--holidays',help='Labelled England and Wales calendar JSON. Unlabelled lists are illustrative only.')
    p=sub.add_parser('extract');p.add_argument('file');p.add_argument('--output');p.add_argument('--ocr',action='store_true',help='Run optional local OCR instead of text extraction')
    p=sub.add_parser('lender-checklist');p.add_argument('file')
    p=sub.add_parser('compare-documents');p.add_argument('files',nargs='+')
    p=sub.add_parser('source-watch');p.add_argument('--allow-network',action='store_true');p.add_argument('--limit',type=int,help='Inspect only the first N monitored sources (default: all)');p.add_argument('--baseline');p.add_argument('--baseline-out');p.add_argument('--fail-on-change',action='store_true');p.add_argument('--output')
    p=sub.add_parser('to-docx');p.add_argument('input');p.add_argument('output')
    p=sub.add_parser('fill-docx');p.add_argument('input');p.add_argument('output');p.add_argument('--data',required=True);p.add_argument('--log',required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='validate':result=validate()
        elif args.command=='validate-tr1-panel6':
            record=json.loads(Path(args.file).read_text(encoding='utf8'))
            errors=validate_tr1_panel6(record.get('addresses') if isinstance(record,dict) else None)
            result={'status':'FAIL' if errors else 'PASS','errors':errors,'disclaimer':'Structural panel 6 checks only; this does not establish address authenticity, authority, complete form validity or readiness to register.'}
        elif args.command=='forms':result=forms(args.query)
        elif args.command=='workflow':result=load('knowledge/workflows/profiles.json') if args.list else workflow(args.profile or '')
        elif args.command=='export-actions':
            from .handoff import export_actions
            result=export_actions(json.loads(Path(args.file).read_text(encoding='utf-8')),args.output)
        elif args.command in ('review','completion'):
            j=json.loads(Path(args.file).read_text(encoding='utf-8'))
            result=review_matter(j) if args.command=='review' else completion(j)
        elif args.command=='building-society-execution':
            record=json.loads(Path(args.file).read_text(encoding='utf8'))
            reviewed=review_matter({'building_society_executions':[record]})
            result={'status':'review_required','legal_approval':False,'issues':reviewed['issues'],'completion_blockers':reviewed['completion_blockers']}
        elif args.command=='sdlt-assess':
            from .sdlt import estimate_assessed_sdlt
            result=estimate_assessed_sdlt(json.loads(Path(args.file).read_text(encoding='utf8')))
        elif args.command=='tax-estimate':result=tax_estimate(args.jurisdiction,args.price,args.as_of,args.additional,acknowledge_simple=args.acknowledge_simple,complexity_flags=args.complexity)
        elif args.command=='deadline':
            from .workbench import read_json
            holidays=read_json(args.holidays) if args.holidays else None
            result=statutory_deadline(args.type,args.event_date,holidays)
        elif args.command=='extract':
            if args.ocr:
                from .ocr import ocr_document
                result=ocr_document(args.file)
            else:result=extract_document(args.file)
        elif args.command=='lender-checklist':
            from .intelligence import lender_candidates
            result=lender_candidates(args.file)
        elif args.command=='compare-documents':
            from .intelligence import compare_document_candidates
            result=compare_document_candidates(args.files)
        elif args.command=='source-watch':
            base=json.loads(Path(args.baseline).read_text(encoding='utf8')) if args.baseline else None
            result=watch(allow_network=args.allow_network,baseline=base,limit=args.limit)
        elif args.command=='to-docx':
            from .documents import to_docx
            result=to_docx(args.input,args.output)
        elif args.command=='fill-docx':
            from .documents import fill_placeholders
            data=json.loads(Path(args.data).read_text(encoding='utf8'))
            result=fill_placeholders(args.input,args.output,data.get('values',{}),allowed=data.get('allowed_fields',[]),source_refs=data.get('source_refs',{}))
            Path(args.log).write_text(json.dumps(result,indent=2),encoding='utf8')
        else:raise LegalReviewRequired('Unsupported command')
        output=json.dumps(result,ensure_ascii=False,indent=2)
        filename=getattr(args,'output',None)
        if args.command in ('extract','source-watch') and filename:
            Path(filename).parent.mkdir(parents=True,exist_ok=True)
            Path(filename).write_text(output+'\n',encoding='utf8')
            print(f'Wrote {filename}')
        elif args.command=='workflow' and filename:
            from .handoff import write_new_text
            write_new_text(Path(filename), lambda stream: stream.write(output+'\n'))
            print(f'Wrote {filename}')
        else:print(output)
        if args.command=='source-watch':
            if args.baseline_out:
                fresh=dict(base or {})
                for row in result['sources']:
                    if row.get('sha256') and row.get('status') == 'fetched':
                        fresh[row['source_id']]=row['sha256']
                output_path=Path(args.baseline_out);output_path.parent.mkdir(parents=True,exist_ok=True)
                output_path.write_text(json.dumps(fresh,indent=2,sort_keys=True)+'\n',encoding='utf8')
            if args.fail_on_change and result['legal_review_queue']:
                print('PUBLIC SOURCE CONTENT CHANGED: specialist review required; see source-watch output',file=sys.stderr)
                return 3
        return 1 if isinstance(result,dict) and result.get('status')=='FAIL' else 0
    except (LegalReviewRequired,FileNotFoundError,ValueError,PermissionError) as exc:
        print(json.dumps({'error':str(exc),'status':'REFUSED_UNVERIFIED_OR_INVALID'},indent=2),file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())

