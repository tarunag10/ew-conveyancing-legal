"""Accessible previews, drafts and reversible integration handoff; no sending or filings."""
from __future__ import annotations

from csv import DictWriter
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from string import Template
import json
from io import StringIO

from .matter_store import MatterError, publish_text
from .matter_intelligence import current_observations

DRAFTS = {
 'enquiry-follow-ups': {
  'subject':'$reference: outstanding replies',
  'body':'''Dear Colleagues,

Please address the following outstanding points against the numbered enquiries.

$issues

Kind regards,
[Authorised fee earner / firm signature]'''},

 'lender-report': {
  'subject':'Matter $reference: lender decision requested on outstanding title/security matters',
  'body':"""Dear Lender Solicitor,

Re: $reference
Property/security: $property
Borrower: $borrower

We act in connection with the above matter. The following matters require confirmation or a written decision under the current offer and your instructions:

$issues

We would be grateful if you would review the above and provide written directions, identifying any conditions or documentation required before drawdown.

For the avoidance of doubt, no lender consent or waiver is assumed pending your written response.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'seller-enquiries': {
  'subject':'$reference: further title and completion enquiries',
  'body':"""Dear Colleagues,

Re: $property
Our reference: $reference

We have reviewed the documents currently available. Please could you provide the following information and supporting documentation:

$issues

We would be grateful if you could identify the source deed, register entry or plan for your replies where relevant.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'client-update': {
  'subject':'$reference: transaction update and outstanding matters',
  'body':"""Dear Client,

Re: $property

We are progressing your matter. The principal points still requiring attention are:

$issues

Please note that any proposed completion date remains subject to outstanding documentation, lender requirements and the solicitor's final review. We will confirm the position once those checks have been completed.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'auction-extension':{
  'subject':'$reference: request for extension of completion',
  'body':"""Dear Colleagues,

Re: $property
Our reference: $reference

We write to request your client's agreement to extend the contractual completion date to [INSERT PROPOSED DATE].

Please confirm your client's instructions, the precise terms of any agreed extension, whether interest or other rights are reserved, and whether any notice to complete has been or will be served.

No amendment to the contract or waiver is assumed unless expressly agreed in writing.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'completion-chaser':{
  'subject':'$reference: urgent confirmation of completion requirements',
  'body':"""Dear Colleagues,

Re: $property
Our reference: $reference

Please may we have an urgent update on the outstanding matters listed below, together with any revised completion statement and confirmation of the relevant completion arrangements:

$issues

We would be grateful for a response as soon as practicable. This email does not constitute an undertaking or acceptance of any revised terms.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'lender-cot-query':{
  'subject':'$reference: Certificate of Title / Report on Title submission instructions',
  'body':"""Dear Lender Completions Team,

Re: $reference
Property/security: $property

Please would you confirm the approved current Certificate of Title or Report on Title form applicable to this facility, the authorised submission method (including case-specific electronic portal where applicable), the minimum notice for drawdown and any outstanding conditions.

We should be grateful if you would also identify the appropriate contact or portal access route where the matter is not visible.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'registration-requisition':{
  'subject':'$reference: HM Land Registry requisition response (draft)',
  'body':"""Dear HM Land Registry,

Re: $reference
Property: $property
Application reference: [INSERT APPLICATION REFERENCE]
Requisition dated: [INSERT ACTUAL DATE]

We refer to the requisition and set out below our proposed response, subject to verification against the notice and documents:

$issues

Enclosures and supporting evidence: [INSERT PRECISE DOCUMENT REFERENCES]

Please note that this is a draft for solicitor review. No application or response has been submitted.

Yours faithfully,
[Authorised fee earner / firm signature]"""},
 'security-consent':{
  'subject':'$reference: prior chargeholder consent / charge ranking',
  'body':"""Dear Colleagues,

Re: $property

We act in the above transaction. Please confirm whether the proposed additional charge is permitted under the existing security and what formal consent, restriction compliance or priority deed is required.

The following points remain under review:

$issues

Please supply any applicable lender-approved consent or deed requirements in writing.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'postcompletion-chaser':{
  'subject':'$reference: post-completion registration outstanding items',
  'body':"""Dear Colleagues,

Re: $property

We are reviewing the outstanding post-completion position and would be grateful if you would respond to the matters below with the supporting evidence:

$issues

We will update the registration record after checking the actual application, receipt, requisitions and official copies.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'redemption-statement':{
  'subject':'$reference: redemption statement request',
  'body':"""Dear Redemption Team,

Re: $property
Our reference: $reference

Please could you provide an up-to-date redemption statement calculated to the anticipated completion date of [INSERT ACTUAL DATE], including any daily interest, fees, discharge process and relevant payment instructions.

Please confirm the amount's validity period and any requirements for a revised statement if completion is deferred.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'funds-request':{
  'subject':'$reference: completion balance and funds arrangements',
  'body':"""Dear Client,

Re: $property

We will provide a final completion statement when the purchase figures, lender advance and disbursements have been independently checked. Please do not transfer funds using bank details supplied in an unexpected email; confirm payment instructions through the firm's established independent verification procedure.

The following items remain outstanding:

$issues

Any amount or deadline must be confirmed by the authorised fee earner from the verified client ledger and final statement.

Kind regards,
[Authorised fee earner / firm signature]"""},
 'execution-clarification':{
  'subject':'$reference: executed deed / correct execution particulars',
  'body':"""Dear Colleagues,

Re: $property

Please provide the execution-ready deed with the correct legal entity and appropriate signatory/execution provisions. The following points require confirmation:

$issues

We will review the executed original against the current requirements before confirming satisfaction.

Kind regards,
[Authorised fee earner / firm signature]"""},
}


def _observed(m:dict,field:str)->str:
    vals = current_observations(m, field)
    if len(vals)==1:
        x=vals[0]
        return str(x.get('value','[UNCONFIRMED]'))+' [UNVERIFIED: '+str(x.get('document_id','?'))+']'
    if len(vals)>1:return '[CONFLICTING / MULTIPLE DOCUMENT VALUES: SOLICITOR TO CONFIRM]'
    return '[NOT SUPPLIED]'

def draft(matter:dict,report:dict,kind:str)->dict:
    if kind not in DRAFTS:raise MatterError('Unknown draft kind; available: '+', '.join(sorted(DRAFTS)))
    visible = [x for x in report['issues'] if not x['id'].startswith(('ENQUIRY-', 'RES-', 'CASE-'))]
    data={
        'reference':matter['matter_id'],
        'property':_observed(matter,'property_address'),
        'borrower':_observed(matter,'buyer_name'),
        'issues':'\n'.join(f"{i}. {x['title']}\n   Proposed next step: {x['suggested_action']}\n   Evidence: {', '.join(x.get('evidence_refs') or []) or '[VERIFY SOURCE]'}" for i,x in enumerate(visible[:16],1)) or '[No verified outstanding list supplied; manual review required]'
    }
    included = min(16, len(visible))
    if kind == 'enquiry-follow-ups':
        drafts = [r['follow_up'] for r in report['enquiries']['items'] if r['follow_up']]
        included = len(drafts)
        data['issues'] = '\n\n'.join(drafts) or '[No current follow-up points. Do not send.]'
    t=DRAFTS[kind]
    return {'draft_type':kind,'subject':Template(t['subject']).safe_substitute(data),
            'body':Template(t['body']).safe_substitute(data),
            'status':'DRAFT ONLY – NOT APPROVED OR SENT',
            'open_issues_included':included,'unlisted_issues':max(0,len(report['issues'])-included),
            'warnings':['Review legal scope, actual parties, names, references, dates and all evidence before use.',
                        'No email, certification, undertaking or filing is sent by this command.']}

def _revision_lines(report):
    for row in report.get('evidence_revisions', {}).get('replacements', []):
        changed = ', '.join(row['affected_requirements']) or 'none'
        yield (f"{row['old_id']} → {row['new_id']} (revision {row['revision']}). "
               f"Requirements reopened at replacement: {changed}.")


def _finance_lines(report):
    result = report['financial_reconciliation']
    yield f"State: {result['state']}"
    if result.get('stale_source_ids'):
        yield "Recheck superseded sources: " + ', '.join(result['stale_source_ids'])
    ledger = result.get('ledger')
    if not ledger:
        yield 'No line-level comparison supplied.'
        return
    for key in ('expected', 'actual'):
        group = ledger[key]
        yield (f"{key.title()} in pence: incoming {group['incoming_pence']:,}, "
               f"outgoing {group['outgoing_pence']:,}, shortfall {group['shortfall_pence']:,}.")
    for diff in ledger['discrepancies']:
        yield diff['kind'] + ' — ' + ', '.join(f'{k}: {v}' for k, v in diff.items() if k != 'kind')


def _diary_detail(row):
    detail = [row['notes'], "Owner " + (row['owner'] or "unassigned"), row['timezone']]
    if row.get('delivery_by_noon_date'):
        detail.append("Delivery target 12:00 on " + row['delivery_by_noon_date'])
    if row.get('certificate_expiry'):
        detail.append("Certificate records " + row['certificate_expiry'])
    if row.get('calendar'):
        detail.append("Calendar " + row['calendar']['version'])
    if row.get('evidence'):
        e = row['evidence']
        detail.append(f"Source {e['document_id']} revision {e['revision']} at {e['locator']}")
    return " · ".join(detail)


def _enquiry_lines(report):
    register = report.get("enquiries", {})
    for row in register.get("items", []):
        flags = ", ".join(row["flags"]) or "no open flags"
        yield (f"{row['id']} ({row['issue_id']}, {row['version']}) · {row['stage']} · {row['phase']} · "
               f"lender {row['lender']['status']} · {flags}. {row['next_action']}")
        if row["follow_up"]:
            yield "Follow-up draft for review. " + row["follow_up"].replace("\n", " ")
    if register.get("items"):
        for key in ("exchange", "completion"):
            yield key.title() + " enquiry blockers · " + (", ".join(register[key+"_blockers"]) or "none recorded")
        yield register["scope"]


def markdown_report(report:dict)->str:
    lines=[f"# Matter {report['matter_id']}: preflight review",'',
           '> DRAFT, UNSUPERVISED: not a title certificate, lender consent or completion authority.', '',
           f"Risk: **{report['risk_level']}** | Open findings: **{report['issue_count']}**",'',
           '## Findings','']
    for i,x in enumerate(report['issues'],1):
        lines.extend([f"### {i}. {x['title']} ({x['severity']})",'',
                      'Finding ID: '+str(x.get('id') or x.get('issue_id') or 'Unassigned'),
                      'Evidence: '+(', '.join(x.get('evidence_refs') or []) or 'Not supplied'),'',
                      'Action: '+x.get('suggested_action',''), ''])
    lines.extend(['## Deadlines',''])
    for d in report['deadlines']['deadlines']:
        lines.append(f"- {d['title']}: **{d['due_date'] or 'Unresolved'}**. {_diary_detail(d)}")
    enquiries = list(_enquiry_lines(report))
    if enquiries:
        lines.extend(['', '## Enquiry register', '', *('- ' + line for line in enquiries)])
    revisions = list(_revision_lines(report))
    if revisions:
        lines.extend(['', '## Evidence revisions', '', *('- ' + line for line in revisions)])
    lines.extend(['','## Financial reconciliation','', *('- ' + line for line in _finance_lines(report)), '',
                  '## Approval','', 'No legal sign-off, lender instruction acceptance, funds release or registration is inferred.',''])
    return '\n'.join(lines)

def export_handoff(report:dict,outfile:str,format:str='csv')->dict:
    path=Path(outfile)
    tasks=[{'matter_id':report['matter_id'],'issue_id':x['issue_id'],'action':x['action'],
            'owner':x.get('owner') or '', 'deadline':x.get('deadline') or '',
            'status':x['status'],'external_system_status':'NOT SENT'} for x in report['actions']]
    if format=='csv':
        with StringIO(newline='') as f:
            writer=DictWriter(f,fieldnames=['matter_id','issue_id','action','owner','deadline','status','external_system_status']);writer.writeheader();writer.writerows(
                {key: "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
                 for key, value in task.items()} for task in tasks)
            publish_text(path, f.getvalue())
    elif format=='json':
        publish_text(path, json.dumps({'format':'offline_pending_approval','system':'not_connected','tasks':tasks},indent=2)+'\n')
    else:raise MatterError('Export format must be csv or json')
    return {'output':str(path),'task_count':len(tasks),'integration':'file_based_manual_handoff_only','remote_updates':0,'status':'PREVIEW_NOT_UPLOADED'}

def html_dashboard(report:dict)->str:
    mid=escape(report['matter_id']);risks=escape(report['risk_level']);rows=[]
    for x in report['issues']:
        refs=escape('; '.join(x.get('evidence_refs') or []))
        rows.append('<tr><th scope="row">'+escape(x['id'])+'</th><td>'+escape(x['severity'])+'</td><td>'+escape(x['title'])+'</td><td>'+refs+'</td><td>'+escape(x['suggested_action'])+'</td></tr>')
    detail = ''
    for heading, entries in [('Enquiry register', _enquiry_lines(report)), ('Evidence revisions', _revision_lines(report)),
                             ('Financial reconciliation', _finance_lines(report))]:
        items = ''.join('<li>' + escape(line) + '</li>' for line in entries)
        if items:
            detail += '<section><h2>' + heading + '</h2><ul>' + items + '</ul></section>'
    dates=[]
    for x in report['deadlines']['deadlines']:
        dates.append('<li>'+escape(x['title'])+': <strong>'+escape(x['due_date'] or 'UNRESOLVED')+'</strong>. '+escape(_diary_detail(x))+'</li>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      '<title>Matter '+mid+' review</title><style>body{font:1.13rem/1.55 system-ui,sans-serif;margin:auto;padding:1.2rem;max-width:80rem;color:#131313;background:#fff}'
      ':focus-visible{outline:3px solid #005fcc}table{border-collapse:collapse;width:100%}th,td{border:1px solid #444;padding:.5rem;text-align:left;vertical-align:top}'
      'th{background:#eee}caption{text-align:left;font-weight:bold}a{color:#0645ad} .warning{border-left:.35rem solid #9b3700;padding:1rem;background:#fff4e9}'
      '@media(prefers-color-scheme:dark){body{background:#161616;color:#fff}th{background:#2b2b2b}a{color:#9cd1ff}.warning{background:#43291e}}</style></head><body>'
      '<main><h1>Conveyancing preflight: '+mid+'</h1><p class="warning"><strong>NOT A LEGAL CERTIFICATION.</strong> No submissions, lender waivers or funds releases were performed.</p>'
      '<section aria-labelledby="status"><h2 id="status">Current review</h2><p>Risk: <strong>'+risks+'</strong>. Findings: <strong>'+str(report['issue_count'])+'</strong>.</p></section>'
      '<section aria-labelledby="findings"><h2 id="findings">Review findings</h2><table><caption>Evidence-linked outstanding checks</caption>'
      '<thead><tr><th scope="col">Issue</th><th scope="col">Risk</th><th scope="col">Finding</th><th scope="col">Evidence</th><th scope="col">Next action</th></tr></thead><tbody>'
      +''.join(rows)+'</tbody></table></section><section aria-labelledby="dates"><h2 id="dates">Indicative deadlines</h2><ul>'
      +''.join(dates)+'</ul></section>'+detail+'<p>Generated '+escape(datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'))+'. Review official live sources and all originals.</p></main></body></html>')
