"""Matter-aware conveyancing workbench CLI.

Usage: python -m conveyancing_skill.workbench --help
All remote side effects are deliberately disabled: draft/preview/export only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from .matter_store import publish_text, MatterError, new_matter, read_matter, validate_matter, write_matter, verify_audit, timestamp, digest
from .matter_intelligence import ingest_into, compare_text_files
from .matter_rules import review, deadlines, lender_lookup, AUTHORITIES, accounting
from .matter_outputs import draft, export_handoff, html_dashboard, markdown_report, DRAFTS
from .matter_lifecycle import security_map, requisitions, post_completion, form_preflight
from . import __version__


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise MatterError('Duplicate JSON key: ' + key)
            result[key] = value
        return result

    def reject_constant(value):
        raise MatterError('Invalid JSON number: ' + value)

    return json.loads(Path(path).read_text(encoding='utf-8'),
                      object_pairs_hook=unique, parse_constant=reject_constant)

def lender_data():
    module=Path(__file__).resolve()
    for root in (module.parents[2],module.parent/'data'):
        candidate=root/'knowledge/lenders/lender-directory.json'
        if candidate.is_file():
            data = read_json(candidate)
            rows = data.get('lenders') if isinstance(data, dict) else None
            if not isinstance(rows, list) or not rows or not data.get('research_as_of'):
                raise MatterError('Lender directory is empty, undated or malformed')
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get('lender'), str) or not row['lender'].strip():
                    raise MatterError('Invalid lender directory entry')
                aliases = row.get('aliases', [])
                if not isinstance(aliases, list) or not all(isinstance(name, str) for name in aliases):
                    raise MatterError('Invalid lender aliases')
            return data
    raise MatterError('Lender index not installed. Verify source packaging.')

def save_output(value,output:str|None,kind='json'):
    data=(json.dumps(value,indent=2,ensure_ascii=False,sort_keys=True)+'\n') if kind=='json' else value
    if output:
        f=Path(output)
        publish_text(f, data)
        return {'written':str(f),'kind':kind,'status':'LOCAL OUTPUT ONLY'}
    if kind=='html':return {'html':data,'status':'NOT HOSTED'}
    if kind=='markdown':return {'markdown':data}
    return value

def merge_manual(m:dict,updates:dict)->dict:
    if not isinstance(updates, dict):
        raise MatterError('Patch must be an object')
    allowed={'roles','requirements','securities','building_society_executions','dates','financials','registration','execution','specialist','lender','post_completion'}
    notallowed=set(updates)-allowed
    if notallowed:raise MatterError('Disallowed fields in manual patch: '+', '.join(sorted(notallowed)))
    for k,v in updates.items():
        if k=='roles' and not isinstance(v,list):raise MatterError('roles must be a list')
        if k in ('requirements','securities','execution') and not isinstance(v,list):raise MatterError(k+' must be an array')
        if k in ('dates','financials','registration','specialist','lender','post_completion') and not isinstance(v,dict):raise MatterError(k+' must be an object')
        if k == 'dates':
            old = m.get('dates', {})
            if not isinstance(v.get('evidence', {}), dict) or not isinstance(v.get('required_triggers', []), list):
                raise MatterError('Invalid date controls')
            if set(old.get('evidence', {})) - set(v.get('evidence', {})):
                raise MatterError('Do not drop diary evidence in a date update')
            if set(old.get('required_triggers', [])) - set(v.get('required_triggers', [])):
                raise MatterError('Keep required diary triggers in a date update')
        if k == 'financials':
            for field in ('ledger', 'source_document_ids'):
                if field in m.get(k, {}) and field not in v:
                    raise MatterError('Financial update must retain ' + field)
        if k == 'requirements':
            stale = {row['id'] for row in m.get(k, []) if row.get('superseded')}
            if stale.difference(row.get('id') for row in v if isinstance(row, dict)):
                raise MatterError('Reassess superseded requirements before removing them')
        m[k]=v
    m.setdefault('events',[]).append({'at':timestamp(),'event':'manual_data_patch','fields':sorted(updates),'status':'unverified_input_requires_solicitor_review'})
    return m

def obs_add(m:dict,field:str,value:str,document_id:str,locator:str)->dict:
    doc = next((d for d in m['documents'] if d['document_id'] == document_id), None)
    if doc is None or doc.get('review_state') == 'superseded':
        raise MatterError('Observation must cite a current document ID')
    if not field or len(field)>80 or not all(x.isalnum() or x=='_' for x in field):raise MatterError('Invalid field')
    if not value or len(value)>400:raise MatterError('Observation value must be supplied (max 400 characters)')
    if not locator.strip():raise MatterError('Observation requires page, clause or section locator')
    m.setdefault('fact_observations',{}).setdefault(field,[]).append({'field':field,'value':value,
      'document_id':document_id,'locator':locator,
      **({'document_revision':doc.get('revision', 1), 'document_sha256':doc['sha256']} if doc.get('sha256') else {}),'verification':'manually_recorded_not_independently_verified','recorded_at':timestamp()})
    return m

def build_parser():
    p=argparse.ArgumentParser(prog='conveyancing-workbench',description='Local solicitor-supervised conveyancing matter engine; NEVER signs, files, sends or releases funds.')
    p.add_argument('--version',action='version',version=f'%(prog)s {__version__}')
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('init',help='Create a pseudonymous private matter JSON and chained audit')
    q.add_argument('file');q.add_argument('--matter-id',required=True);q.add_argument('--jurisdiction',required=True,choices=['England','Wales']);q.add_argument('--transaction-type',required=True)
    q=sub.add_parser('add-document',help='Read PDF/DOCX/TXT/MD and append candidate evidence')
    q.add_argument('matter');q.add_argument('document');q.add_argument('--id',required=True);q.add_argument('--type',default='other')
    q.add_argument('--supersedes', metavar='OLD_ID', help='Replace a current document of the same type and reopen affected decisions')
    q=sub.add_parser('add-observation',help='Append source-located, unverified matter fact')
    q.add_argument('matter');q.add_argument('--field',required=True);q.add_argument('--value',required=True);q.add_argument('--document-id',required=True);q.add_argument('--locator',required=True)
    q=sub.add_parser('update-data',help='Apply a controlled manual factual patch, never lawyer approval')
    q.add_argument('matter');q.add_argument('--patch',required=True)
    for key in ('record-enquiries', 'import-enquiries'):
        q=sub.add_parser(key, help='Append reviewed events or import a fresh initial enquiry tracker')
        q.add_argument('matter')
        q.add_argument('input')
    for key in ('review','enquiries','deadlines','accounting','security-map','form-preflight'):
        q=sub.add_parser(key);q.add_argument('matter');q.add_argument('--output')
    q = sub.add_parser('precedent', help='Prepare a private evidence-linked working text')
    q.add_argument('matter')
    q.add_argument('code')
    q.add_argument('--answers', required=True)
    export = q.add_mutually_exclusive_group()
    export.add_argument('--output')
    export.add_argument('--word-bundle', help='New private directory for Word and a separate evidence log')
    q = sub.add_parser('library', help='List original precedent texts and intake requirements')
    q.add_argument('--code')
    q = sub.add_parser('record-check', help='Append an evidence-bound scenario or correction')
    q.add_argument('matter')
    q.add_argument('--input', required=True)
    q = sub.add_parser('case-checks', help='Private current checks across all subjects')
    q.add_argument('matter')
    q.add_argument('--output')
    q = sub.add_parser('scenario', help='Standalone unverified structured comparison')
    q.add_argument('code')
    q.add_argument('--input', required=True)
    q.add_argument('--jurisdiction', choices=('England', 'Wales'), required=True)
    q.add_argument('--output')
    q = sub.add_parser('record-residential', help='Append one private, revision-bound residential batch')
    q.add_argument('matter')
    q.add_argument('--input', required=True)
    q = sub.add_parser('residential', help='Inspect the residential register or prepare a working draft')
    q.add_argument('matter')
    group = q.add_mutually_exclusive_group()
    group.add_argument('--intake', action='store_true')
    group.add_argument('--draft', choices=('BUY', 'SEL', 'CMP', 'REG', 'REPLY', 'REFERRAL'))
    q.add_argument('--output')
    for name in ('transaction', 'record-transaction'):
        q = sub.add_parser(name)
        q.add_argument('matter')
        q.add_argument('--profile', required=True)
        if name == 'transaction':
            q.add_argument('--as-of', required=True)
            q.add_argument('--format', choices=('json', 'html'), default='json')
            q.add_argument('--output')
        else:
            q.add_argument('--records', required=True)
    q=sub.add_parser('post-completion');q.add_argument('matter');q.add_argument('--as-of');q.add_argument('--output')
    q=sub.add_parser('requisitions');q.add_argument('matter');q.add_argument('--as-of');q.add_argument('--output')
    q=sub.add_parser('compare');q.add_argument('old_document');q.add_argument('new_document');q.add_argument('--output')
    q=sub.add_parser('lender');q.add_argument('name');q.add_argument('--output')
    q=sub.add_parser('draft');q.add_argument('matter');q.add_argument('--kind',required=True,choices=sorted(DRAFTS));q.add_argument('--output')
    q=sub.add_parser('report-md');q.add_argument('matter');q.add_argument('--output')
    q=sub.add_parser('dashboard');q.add_argument('matter');q.add_argument('--output',required=True)
    q=sub.add_parser('handoff');q.add_argument('matter');q.add_argument('--output',required=True);q.add_argument('--format',choices=['csv','json'],default='csv')
    q=sub.add_parser('audit');q.add_argument('matter')
    q=sub.add_parser('validate');q.add_argument('matter',nargs='?')
    return p

def main(argv=None):
    args=build_parser().parse_args(argv)
    try:
        action=args.command
        if action=='init':
            result=write_matter(args.file,new_matter(args.matter_id,args.jurisdiction,args.transaction_type),'matter_created')
        elif action=='add-document':
            m=read_matter(args.matter);expected=digest(m);result=ingest_into(m,args.document,args.id,args.type)
            detail = {'document_id': args.id}
            if args.supersedes is not None:
                from .revisions import supersede
                result['replacement'] = supersede(m, args.supersedes, args.id)
                detail['supersedes'] = args.supersedes
            action = 'source_replaced' if args.supersedes is not None else 'source_added'
            result={'ingestion':result,'save':write_matter(args.matter,m,action,detail,expected_revision=expected)}
        elif action=='add-observation':
            m=read_matter(args.matter);expected=digest(m)
            obs_add(m,args.field,args.value,args.document_id,args.locator)
            result=write_matter(args.matter,m,'observation_added',{'field':args.field,'document_id':args.document_id},expected_revision=expected)
        elif action in ('record-enquiries', 'import-enquiries'):
            from .enquiries import append_batch, from_schedule
            m = read_matter(args.matter)
            expected = digest(m)
            payload = read_json(args.input)
            if action == 'import-enquiries':
                payload = from_schedule(m, payload)
            ids = append_batch(m, payload)
            result = {'appended': ids, 'external_actions': 0}
            if ids:
                result['save'] = write_matter(args.matter, m, action, {'event_ids': ids}, expected_revision=expected)
        elif action=='update-data':
            m=read_matter(args.matter);expected=digest(m);patch=read_json(args.patch)
            result=write_matter(args.matter,merge_manual(m,patch),'manual_data_patch',{'fields':sorted(patch)},expected_revision=expected)
        elif action == 'library':
            from .precedents import library
            if args.code and args.code not in library():
                raise MatterError('Unknown precedent')
            result = library()[args.code] if args.code else library()
        elif action == 'precedent':
            from .precedents import prepare
            prepared = prepare(read_matter(args.matter), args.code, read_json(args.answers))
            if args.word_bundle:
                from .form_outputs import publish
                from .precedents import word_review
                from hashlib import sha256
                document = word_review(prepared)
                prepared['word_sha256'] = sha256(document).hexdigest()
                publish(args.word_bundle, prepared, document)
                result = {'status': 'private_review', 'written': args.word_bundle}
            else:
                result = save_output(prepared, args.output)
        elif action == 'scenario':
            from .case_checks import assess
            result = save_output(assess(args.code, read_json(args.input), args.jurisdiction), args.output)
        elif action=='compare':result=save_output(compare_text_files([args.old_document,args.new_document]),args.output)
        elif action=='lender':result=save_output(lender_lookup(args.name,lender_data()),args.output)
        elif action=='audit':
            result=verify_audit(args.matter)
            result['status']='PASS' if result['valid'] else 'FAIL'
        elif action=='validate':
            d=lender_data();lenders=d.get('lenders',[])
            result={'status':'PASS','lender_directory_entries':len(lenders),'verified_lender_snapshot':d.get('research_as_of'),
                    'legal_authorities':AUTHORITIES,'disclaimers':['No live lawyer approval, legal rule effect or lender route verified by this structural check.']}
            if args.matter:
                m=read_matter(args.matter);result['matter_errors']=validate_matter(m)
                result['audit']=verify_audit(args.matter)
                if result['matter_errors'] or not result['audit'].get('valid'):result['status']='FAIL'
        else:
            m=read_matter(args.matter);lr=lender_data()
            if action == 'record-check':
                from .case_checks import append as append_check
                expected = digest(m)
                item = read_json(args.input)
                result = {'added': append_check(m, item)}
                if result['added']:
                    result['save'] = write_matter(args.matter, m, 'case_check_recorded',
                                                  {'event_id': item['id']}, expected_revision=expected)
            elif action == 'case-checks':
                from .case_checks import project as checks
                result = save_output({'matter_id': m['matter_id'], 'checks': checks(m)}, args.output)
            elif action == 'record-residential':
                from .residential import append
                expected = digest(m)
                batch = read_json(args.input)
                result = {'added': append(m, batch)}
                if result['added']:
                    result['save'] = write_matter(args.matter, m, 'residential_recorded',
                                                  {'event_id': batch['id']}, expected_revision=expected)
            elif action == 'residential':
                from .residential import intake, project, render
                report = intake(m) if args.intake else project(m)
                if args.draft:
                    result = save_output(render(report, args.draft), args.output, 'markdown')
                else:
                    result = save_output(report, args.output)
            elif action == 'transaction':
                from .transaction import transaction, offline
                report = transaction(m, args.profile, args.as_of, lr)
                result = save_output(offline(report) if args.format == 'html' else report, args.output, args.format)
            elif action == 'record-transaction':
                from .transaction import record
                expected = digest(m)
                count = record(m, args.profile, read_json(args.records))
                result = {'added': count}
                if count:
                    result['save'] = write_matter(args.matter, m, 'transaction_recorded',
                                                  {'added': count}, expected_revision=expected)
            elif action=='review': result=save_output(review(m,lr),args.output)
            elif action=='enquiries':
                result=save_output(review(m,lr)['enquiries'],args.output)
            elif action=='deadlines':
                matches=lender_lookup(m.get('lender',{}).get('name',''),lr).get('matches',[])
                result=save_output(deadlines(m,matches[0] if len(matches)==1 else None),args.output)
            elif action=='accounting':result=save_output(accounting(m),args.output)
            elif action=='security-map':result=save_output(security_map(m),args.output)
            elif action=='form-preflight':result=save_output(form_preflight(m),args.output)
            elif action=='requisitions':result=save_output(requisitions(m,args.as_of),args.output)
            elif action=='post-completion':
                matches=lender_lookup(m.get('lender',{}).get('name',''),lr).get('matches',[])
                result=save_output(post_completion(m,args.as_of,matches[0] if len(matches)==1 else None),args.output)
            elif action=='draft':result=save_output(draft(m,review(m,lr),args.kind),args.output)
            elif action=='report-md':result=save_output(markdown_report(review(m,lr)),args.output,'markdown')
            elif action=='dashboard':result=save_output(html_dashboard(review(m,lr)),args.output,'html')
            elif action=='handoff':result=export_handoff(review(m,lr),args.output,args.format)
            else:raise MatterError('Unsupported command')
        print(json.dumps(result,indent=2,ensure_ascii=False,sort_keys=True))
        return 1 if isinstance(result,dict) and result.get('status')=='FAIL' else 0
    except (MatterError,OSError,ValueError,TypeError,ImportError,AttributeError) as e:
        print(json.dumps({'status':'REFUSED_UNVERIFIED_OR_INVALID','error':str(e)},indent=2),file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
