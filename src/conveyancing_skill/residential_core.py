"""Compare independently sourced residential observations. Never infer a legal decision."""
from __future__ import annotations

from datetime import date

# An observation describes one source. Equal field names are intended to agree
# across sources. IDs are pseudonymous keys linked to the underlying documents.
SOURCES = {
    'title': ('title', 'estates plan sellers restrictions charges tenure registration',
              'Obtain the current title, plan and entry schedule for every estate.'),
    'contract': ('contract', 'estates plan sellers buyers price_pence restrictions possession contract_id completion_date',
                 'Check the controlling contract, consideration, parties, extent and possession terms.'),
    'authority': ('cdd', 'sellers authorised_signers capacity', 'Establish each seller’s authority and signing route.'),
    'instructions': ('intake', 'sellers buyers estates price_pence possession completion_date',
                     'Reconcile the client’s instructions with the contract and proposed completion date.'),
    'replies': ('contract', 'estates sellers occupiers possession restrictions unanswered',
                'Obtain current seller replies and supporting material for unanswered points.'),
    'searches': ('searches', 'estates plan open_results currency',
                 'Confirm search extent, currency and resolution of adverse results.'),
    'offer': ('mortgage', 'estates buyers price_pence occupiers lender facility currency',
              'Confirm the operative offer, borrowers, price, security, occupiers and conditions.'),
    'disclosure': ('contract', 'estates sellers occupiers possession restrictions unanswered seller_confirmation',
                   'Obtain the seller’s confirmed disclosure schedule and response instructions.'),
    'signing': ('precompletion', 'contract_id authorised_signers estates execution',
                'Reconcile the signed version and all signatories with the authority record.'),
    'vacancy': ('precompletion', 'estates occupiers possession remaining_occupiers',
                'Reconcile possession arrangements with every occupier and obtain handover evidence.'),
    'redemption': ('precompletion', 'estates sellers charges statement_until release_routes',
                   'Match current redemption figures and a separate release route to each charge.'),
    'security': ('mortgage', 'estates plan buyers lender facility restrictions occupiers',
                 'Reconcile the proposed security schedule with the title and lender instructions.'),
    'mandate': ('intake', 'lender facility estates buyers representation',
                'Verify independent representation, retainer scope and lender identity.'),
    'lease': ('leasehold', 'estates plan outstanding_consents',
              'Review the lease, plan, variations and consent position separately.'),
    'community': ('title', 'estates plan statement_version currency',
                  'Compare the current community statement and unit extent.'),
    'chain': ('title', 'estates sellers missing_links plan',
              'Check the operative deeds, plan and continuity of ownership.'),
}

EXPECTED = {
    'capacity': 'evidenced', 'seller_confirmation': 'recorded', 'execution': 'reviewed',
    'representation': 'separate', 'currency': 'current',
}
LISTS = {'estates', 'sellers', 'buyers', 'authorised_signers', 'restrictions', 'charges',
         'occupiers', 'remaining_occupiers', 'release_routes'}
NONEMPTY = {'estates', 'sellers', 'buyers', 'authorised_signers', 'release_routes'}
OPEN = {'unanswered', 'open_results', 'outstanding_consents', 'missing_links'}


def required(role, tenure, registration, financed):
    """The complete set of independent core observations for one side."""
    if (role not in ('buyer', 'seller', 'lender') or tenure not in ('freehold', 'leasehold', 'commonhold')
            or registration not in ('registered', 'unregistered') or type(financed) is not bool
            or (role == 'lender' and not financed)):
        raise ValueError('Invalid residential role, tenure, registration or funding scope')
    names = ['title', 'contract']
    if role == 'lender':
        names += ['mandate', 'offer', 'security']
    else:
        names += ['authority', 'instructions']
        if role == 'buyer':
            names += ['replies', 'searches']
            if financed:
                names.append('offer')
        else:
            names += ['disclosure', 'signing', 'vacancy']
            if financed:
                names.append('redemption')
    if tenure == 'leasehold':
        names.append('lease')
    elif tenure == 'commonhold':
        names.append('community')
    if registration == 'unregistered':
        names.append('chain')
    return tuple('core_' + name for name in names)


def _identifier(value):
    return (isinstance(value, str) and bool(value) and value == value.strip() and value.isprintable()
            and value.casefold() not in ('unknown', 'unverified', 'pending', 'none', 'n/a', 'tbc', '?'))


def _valid(field, value):
    if field in LISTS:
        return (isinstance(value, list) and (field not in NONEMPTY or bool(value))
                and all(_identifier(item) for item in value) and len(set(value)) == len(value))
    if field in OPEN:
        return value == []
    if field in EXPECTED:
        return value == EXPECTED[field]
    if field == 'price_pence':
        return type(value) is int and value > 0
    if field == 'possession':
        return value in ('vacant', 'occupied')
    if field in ('completion_date', 'statement_until'):
        try:
            return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    return _identifier(value)


def compare(role, tenure, registration, financed, facts):
    """Return stable concerns without echoing values or using another side's records."""
    keys = required(role, tenure, registration, financed)
    if not isinstance(facts, dict):
        raise ValueError('Residential observations must be an object')
    issues = []
    seen = {'tenure': ('scope', tenure), 'registration': ('scope', registration)}
    values = {}

    def flag(code, stage, title, action):
        issues.append(dict(id='CORE-' + role.upper() + '-' + code.upper().replace('_', '-'),
                           stage=stage, title=title, action=action))

    if any(isinstance(k, str) and k.startswith('core_') and k not in keys for k in facts):
        flag('scope', 'intake', 'Observation outside this role or route',
             'Keep each role separate and verify the funding, tenure and title route.')
    for key in keys:
        source = key[5:]
        stage, fields, action = SOURCES[source]
        row = facts.get(key)
        if not isinstance(row, dict) or set(row) != set(fields.split()):
            flag(source, stage, f'Missing or malformed {source} observation', action)
            continue
        for field in fields.split():
            value = row[field]
            code = source + '_' + field
            if not _valid(field, value):
                flag(code, stage, f'Unresolved {field.replace("_", " ")} in {source}', action)
                continue
            normal = frozenset(value) if field in LISTS else value
            values[source, field] = normal
            # Currency is checked separately for each document.
            first, expected = seen.setdefault(field, (source, normal))
            if expected != normal:
                flag(code, stage, f'{field.replace("_", " ").capitalize()} differs between {first} and {source}',
                     action)
    if role == 'seller':
        charges = values.get(('title', 'charges'))
        if charges is not None and bool(charges) != financed:
            flag('charge_scope', 'title', 'Charge schedule and seller funding scope differ',
                 'Investigate every charge and correct the redemption scope.')
        routes = values.get(('redemption', 'release_routes'))
        if routes is not None and charges is not None and routes != charges:
            flag('release_scope', 'precompletion', 'Release routes do not cover exactly the recorded charges',
                 'Document the release method for each charge. Obtain discharge evidence separately.')
        until = values.get(('redemption', 'statement_until'))
        completion = values.get(('contract', 'completion_date'))
        if until and completion and until < completion:
            flag('statement_expired', 'precompletion', 'Statement expires before contractual completion',
                 'Obtain updated figures for the actual completion date.')
        remaining = values.get(('vacancy', 'remaining_occupiers'))
        possession = values.get(('contract', 'possession'))
        if remaining is not None and possession and (
                (possession == 'vacant' and remaining)
                or (possession == 'occupied' and (not remaining or remaining != values.get(('vacancy', 'occupiers'))))):
            flag('possession', 'precompletion', 'Remaining occupiers conflict with the possession arrangements',
                 'Verify each departure or continuing right and reconcile handover instructions.')
    return issues
