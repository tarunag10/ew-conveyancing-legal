"""Deterministic reply triage. Silence from these checks never establishes legal sufficiency."""
import re
import unicodedata

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
_EVASIVE = re.compile(
    r"\b(?:to follow|to be confirmed|not known|unknown|unable to confirm|cannot confirm|"
    r"not in (?:our|the seller's) possession|make (?:your |their )?own (?:enquiries|investigations)|"
    r"see (?:above|previous|earlier)|no (?:further )?(?:reply|comment)|awaiting instructions|"
    r"rely on (?:your|their) own|not aware|no information|tbc|tba|tbd)\b"
)
_CONDITIONAL = re.compile(
    r"\b(?:subject to|provided that|conditional (?:on|upon)|if and when|pending (?:approval|consent)|"
    r"once (?:approved|agreed)|only if)\b"
)
_REQUEST = {
    'missing': 'Please answer this part and supply the supporting evidence.',
    'evasive': 'Please give a specific answer or explain what remains unavailable and when it is expected.',
    'conditional': 'Please identify the outstanding condition and supply evidence when it has been satisfied.',
    'contradiction': 'Please reconcile the discrepancy and supply the current supporting document.',
}
_STATUS = {
    'partial': 'Please complete the outstanding points in your partial response.',
    'conditional': 'Please confirm whether each qualification has been satisfied and provide evidence.',
    'withdrawn': 'Please provide a replacement response to the withdrawn reply.',
    'unanswered': 'Please respond to the outstanding enquiry.',
}


def _valid_id(value):
    return isinstance(value, str) and _ID.fullmatch(value)


def _fields(value, allow_empty=False):
    if not isinstance(value, dict) or any(
        not _valid_id(k) or not isinstance(v, str) or (not allow_empty and not v.strip())
        for k, v in value.items()
    ):
        raise ValueError('Expected part IDs mapped to text')
    return value


def analyse(question, reply):
    """Match by exact question and part IDs. Draft from controlled references only.

    The caller retains earlier replies and decides whether any apparent conflict
    has been reconciled. Expected values are literal agreed comparators, not prompts.
    """
    if (not isinstance(question, dict) or not _valid_id(question.get('id'))
            or not isinstance(question.get('question'), str) or not question['question'].strip()):
        raise ValueError('Invalid question')
    parts = _fields(question.get('parts'))
    expected = _fields(question.get('expected', {}))
    if not parts or not expected.keys() <= parts.keys():
        raise ValueError('Missing parts or unknown comparator')
    status, answers = 'unanswered', {}
    if reply is not None:
        if not isinstance(reply, dict) or not _valid_id(reply.get('id')):
            raise ValueError('Invalid reply')
        if reply.get('question_id') != question['id']:
            raise ValueError('Reply belongs to a different question')
        status = reply.get('status')
        if status not in ('answered', 'partial', 'conditional', 'withdrawn'):
            raise ValueError('Invalid reply status')
        answers = _fields(reply.get('answers'), allow_empty=True)
        if not answers.keys() <= parts.keys():
            raise ValueError('Unmatched reply part')

    flags, requests = [], []
    if status != 'answered':
        flags.append(status)
        requests.append(_STATUS[status])
    if status in ('withdrawn', 'unanswered'):
        requests.append('Please address each part separately (' + ', '.join(sorted(parts)) + ').')
        return {'flags': flags, 'follow_up': '\n'.join([f"Enquiry {question['id']}", *requests])}
    for part in sorted(parts):
        raw = answers.get(part, '').strip()
        normal = unicodedata.normalize('NFKC', raw).casefold().replace('’', "'")
        normal = ' '.join(normal.split())
        gaps = []
        if not any(c.isalnum() for c in normal):
            gaps.append('missing')
        else:
            if normal.rstrip(' .') in {'n/a', 'na', 'not applicable', 'noted', 'as above'} or _EVASIVE.search(normal):
                gaps.append('evasive')
            if _CONDITIONAL.search(normal):
                gaps.append('conditional')
            if part in expected and raw != expected[part].strip():
                gaps.append('contradiction')
        if gaps:
            flags.extend(f'{code}:{part}' for code in gaps)
            requests.append(f"Part {part}. " + ' '.join(_REQUEST[code] for code in gaps))
    draft = '\n'.join([f"Enquiry {question['id']}", *requests]) if requests else ''
    return {'flags': flags, 'follow_up': draft}
