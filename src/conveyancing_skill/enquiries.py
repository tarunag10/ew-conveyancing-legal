"""Replay a private, append-only enquiry register. No external side effects."""
from copy import deepcopy
import re

from .deadline_rules import iso
from .enquiry_lender import assess_lender
from .enquiry_intake import import_schedule, suggestions
from .reply_analysis import analyse
from .matter_store import MatterError


def check(ok, reason):
    if not ok:
        raise MatterError(reason)


def identifier(value):
    check(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', value),
          'Invalid enquiry identifier')
    return value


def fields(row, required, optional=''):
    keys = set(required.split())
    check(isinstance(row, dict) and keys <= row.keys() <= keys | set(optional.split()), 'Unexpected enquiry fields')


def text(value):
    check(isinstance(value, str) and value.strip() and len(value) <= 8000, 'Expected nonblank enquiry text')


def source(docs, entry):
    fields(entry, 'document_id locator')
    doc = docs.get(identifier(entry['document_id']))
    text(entry['locator'])
    check(doc and re.fullmatch('[0-9a-f]{64}', str(doc.get('sha256'))), 'Unknown or unhashed enquiry source')
    return dict(entry, revision=doc.get('revision', 1), sha256=doc['sha256'],
                retired=bool(doc.get('superseded_by') or doc.get('superseded') or
                             doc.get('review_state') in ('superseded', 'withdrawn', 'rejected')))


def replay(matter):
    docs = {d['document_id']: d for d in matter.get('documents', [])}
    records, replies, events = {}, set(), set()
    log = matter.get('enquiry_events', [])
    check(isinstance(log, list), 'Invalid enquiry history')
    for event in log:
        fields(event, 'event_id kind data')
        eid, kind, data = identifier(event['event_id']), event['kind'], event['data']
        check(eid not in events and isinstance(data, dict), 'Duplicate or malformed enquiry event')
        events.add(eid)
        if kind in ('question', 'revise'):
            fields(data, 'id issue_id question parts stage sources', 'lender_scope expected')
            key = identifier(data['id'])
            identifier(data['issue_id'])
            text(data['question'])
            check(data['stage'] in ('exchange', 'completion'), 'Invalid stage')
            check(isinstance(data['sources'], list) and data['sources'], 'Question needs evidence')
            refs = [source(docs, x) for x in data['sources']]
            prior = records.get(key)
            check((prior is None) == (kind == 'question'), 'Use revise for an existing question')
            if prior:
                previous = prior['question']
                check(data['issue_id'] == previous['issue_id'] and data['stage'] == previous['stage'],
                      'Cannot reassign issue or stage')
                check(not previous.get('lender_scope') or data.get('lender_scope'), 'Cannot drop lender referral')
            scope = data.get('lender_scope')
            if 'lender_scope' in data:
                fields(scope, 'lender_id facility_id product representation offer_id title_numbers')
                for name in ('lender_id', 'facility_id', 'product', 'representation'):
                    text(scope[name])
                titles = scope['title_numbers']
                check(isinstance(titles, list) and titles and all(isinstance(t, str) and t.strip() for t in titles)
                      and len(titles) == len(set(titles)), 'Invalid enquiry titles')
                refs.append(source(docs, dict(document_id=scope['offer_id'], locator='offer')))
            analyse(data, None)
            records[key] = dict(question=data, version=eid, refs=refs, phase='proposed',
                                reply=None, referral=None, decision=None, determination=None, differences=set(),
                                reply_ids=[], last_date=None, prior_answers={})
            continue

        state = records.get(identifier(data.get('question_id')))
        check(state, 'Unknown enquiry')
        check(data.get('version') == state['version'], 'Wrong question revision')
        item = {k: v for k, v in data.items() if k != 'version'}
        if kind in ('approve', 'dispatch'):
            fields(item, 'question_id actor date reference')
            text(item['actor'])
            text(item['reference'])
            when = iso(item['date'])
            if kind == 'approve':
                check(state['phase'] == 'proposed', 'Approval must follow proposal')
                state['phase'] = 'approved_draft'
            else:
                check(state['phase'] == 'approved_draft', 'Record draft approval before dispatch')
                state['phase'] = 'dispatch_recorded'
        elif kind == 'reply':
            fields(item, 'question_id id status answers document_id locator received_on')
            check(state['phase'] in ('dispatch_recorded', 'reply_received'), 'Record dispatch first')
            rid = identifier(item['id'])
            check(rid not in replies, 'Reply already assigned')
            replies.add(rid)
            when = iso(item.pop('received_on'))
            ref = source(docs, {k: item.pop(k) for k in ('document_id', 'locator')})
            analyse(state['question'], item)
            for part, value in item['answers'].items():
                if not isinstance(value, str) or not value.strip():
                    continue
                normal = ' '.join(value.casefold().split())
                previous = state['prior_answers'].get(part)
                if previous and previous != normal:
                    state['differences'].add(part)
                state['prior_answers'][part] = normal
            state['reply_ids'].append(rid)
            state.update(phase='reply_received', received=when, reply=item, reply_ref=ref, determination=None, decision=None, referral=None)
        elif kind == 'refer':
            fields(item, 'question_id reply_id date actor reference')
            check(state['question'].get('lender_scope') and state['reply']
                  and item['reply_id'] == state['reply']['id'], 'Referral requires a scoped current reply')
            text(item['actor'])
            text(item['reference'])
            when = iso(item['date'])
            state.update(referral=item, determination=None, decision=None)
        elif kind in ('lender', 'determine'):
            check(state['reply'] and item.get('reply_id') == state['reply']['id'], 'Wrong or superseded reply')
            when = iso(item.get('reviewed_at'))
            text(item.get('reviewed_by'))
            if kind == 'lender':
                check(state['question'].get('lender_scope'), 'No matching lender instruction')
                fields(item, 'question_id reply_id document_id locator reviewed_at reviewed_by decision_date status lender_scope',
                       'conditional conditions withdrawn superseded')
                origin = iso(state['referral']['date']) if state['referral'] else state['received']
                check(iso(item['decision_date']) >= origin, 'Decision predates the reply or referral')
                source(docs, dict(document_id=item.get('document_id'), locator=item.get('locator')))
                assess_lender(matter, state['question'], state['reply'], item)
                state.update(decision=item, determination=None)
            else:
                fields(item, 'question_id reply_id reviewed_at reviewed_by result reason', 'reconciled_replies')
                text(item['reason'])
                check(item['result'] in ('satisfied', 'further_required'), 'Invalid assessment')
                if 'reconciled_replies' in item:
                    check(item['reconciled_replies'] == state['reply_ids'], 'Review every reply in order')
                state['determination'] = item
        else:
            raise MatterError('Unknown enquiry event')
        check(not state['last_date'] or when >= state['last_date'], 'Enquiry events out of order')
        state['last_date'] = when
    return records


def project(matter, issues=()):
    records = replay(matter)
    rows = []
    for key, state in records.items():
        q, reply = state['question'], state['reply']
        determination = state['determination'] or {}
        result = analyse(q, reply)
        lender = assess_lender(matter, q, reply, state['decision'])
        lender['referral_recorded'] = bool(state['referral'])
        refs = list(state['refs'])
        if reply:
            refs.append(state['reply_ref'])
        if state['decision']:
            refs.append(source({d['document_id']: d for d in matter['documents']},
                               {k: state['decision'][k] for k in ('document_id', 'locator')}))
        flags = list(result['flags']) + list(lender['flags'])
        stale = [r['document_id'] for r in refs if r['retired']]
        if stale:
            flags.append('superseded_evidence')
        if state['differences'] and not determination.get('reconciled_replies'):
            flags.append('conflicting_replies')
        if determination.get('result') != 'satisfied':
            flags.append('practitioner_review_required')
        phase = state['phase']
        if not flags:
            phase = 'resolved'
        elif stale or determination or reply and (result['flags'] or 'conflicting_replies' in flags):
            phase = 'reopened'
        follow = result['follow_up'] if reply and not stale else ''
        if not follow and not stale and 'conflicting_replies' in flags:
            follow = f"Enquiry {key}. Please reconcile the differing replies for parts " + ', '.join(sorted(state['differences'])) + '.'
        if stale:
            next_action = 'Review replacement evidence and refresh the affected question or reply.'
        elif not reply:
            next_action = 'Review the draft and record any actual dispatch or reply.'
        elif result['flags'] or 'conflicting_replies' in flags:
            next_action = 'Reconcile the outstanding answers and evidence before relying on the reply.'
        elif lender['flags']:
            next_action = ('Chase the recorded referral for a written decision on this reply and offer.'
                           if lender['referral_recorded'] else
                           'Review referral requirements and obtain a written lender decision for this reply and offer.')
        else:
            next_action = 'Record the practitioner determination.' if flags else 'No open enquiry action.'
        rows.append(dict(id=key, issue_id=q['issue_id'], question=q['question'], parts=deepcopy(q['parts']),
                         version=state['version'], phase=phase,
                         stage=q['stage'], flags=flags, lender=lender, next_action=next_action,
                         reply_ids=state['reply_ids'], changed_parts=sorted(state['differences']),
                         references=refs, follow_up=follow))
    candidates = suggestions(dict(matter, enquiries=[r['question'] for r in records.values()]), list(issues))
    exchange = [r['id'] for r in rows if r['flags'] and r['stage'] == 'exchange']
    completion = [r['id'] for r in rows if r['flags']]
    return dict(items=rows, candidates=candidates, candidate_count=len(candidates), exchange_blockers=exchange, completion_blockers=completion,
                open=len(completion), scope='Recorded enquiries only. Review untriaged candidates separately.',
                external_actions=0, authorised=False)


def append_batch(matter, payload):
    fields(payload, 'matter_id events')
    check(payload['matter_id'] == matter['matter_id'], 'Wrong matter')
    events = payload['events']
    check(isinstance(events, list) and events, 'No enquiry events supplied')
    history = matter.get('enquiry_events', [])
    known = {e['event_id']: e for e in history}
    additions = []
    for event in events:
        fields(event, 'event_id kind data')
        eid = identifier(event['event_id'])
        if eid in known:
            check(known[eid] == event, 'Enquiry event ID reused with different content')
            continue
        additions.append(deepcopy(event))
    candidate = dict(matter, enquiry_events=history + additions)
    states = replay(candidate)
    for event in additions:
        data = event['data']
        key = data.get('question_id') or data.get('id')
        state = states[key]
        if event['kind'] in ('question', 'revise', 'approve', 'dispatch'):
            check(not any(r['retired'] for r in state['refs']), 'Question refers to superseded evidence')
        if event['kind'] in ('reply', 'lender'):
            doc = next(d for d in matter['documents'] if d['document_id'] == data['document_id'])
            check(not source({doc['document_id']: doc}, {'document_id': data['document_id'],
                                                        'locator': data['locator']})['retired'], 'Inactive response')
    project(candidate)
    if additions:
        matter['enquiry_events'] = candidate['enquiry_events']
    return [e['event_id'] for e in additions]


def from_schedule(matter, schedule):
    return dict(matter_id=matter['matter_id'], events=[
        dict(event_id='import-' + q['id'], kind='question', data=q) for q in import_schedule(matter, schedule)])
