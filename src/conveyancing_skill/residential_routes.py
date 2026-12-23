"""Structured comparisons for the RP briefs. No authority or legal decision is inferred.

Values represent source-located observations supplied by the workbench, never
document text, case instructions or approval flags. A match is a consistency
check only. Money is integer pence and shares are integer basis points.
Plan IDs are normalised extent keys from independent review, never raw document IDs.
Each comparison covers a single link, adult or charge and title pair.
"""
from datetime import date
from operator import eq, ne, le

ALL = ('buyer', 'seller', 'lender')
FUNDED = ('buyer', 'lender')


def same(a, b, message):
    return ((a, b), eq, message)


def choice(key, message, *allowed):
    return ((key,), lambda value: value in allowed, message)


def ordered(a, b, message):
    return ((a, b), le, message)


def route(name, stage, roles, action, *checks):
    return dict(name=name, stage=stage, roles=roles, action=action,
                required=tuple(dict.fromkeys(field for fields, _, _ in checks for field in fields)),
                checks=checks)


ROUTES = {
    'RP01': route('Freehold buyer', 'title', ALL, 'obtain operative transfer and plan',
                  same('register_transfer_id', 'operative_transfer_id', 'Filed transfer does not match the operative deed.'),
                  same('register_plan_id', 'transfer_plan_id', 'Reconcile the extent shown in the register and transfer plans.')),
    'RP02': route('Freehold seller', 'title', ALL, 'require discharge evidence',
                  same('charge_id', 'release_charge_id', 'Release identifies a different charge.'),
                  same('charged_title', 'release_title', 'Release does not cover the intended title.'),
                  choice('release_kind', 'A payment annotation alone does not establish discharge.',
                         'ds1', 'eds1', 'endorsed_receipt', 'cancellation', 'release')),
    'RP03': route('Joint purchase', 'intake', ('buyer',), 'obtain joint instructions',
                  same('first_ownership', 'second_ownership', 'Ownership instructions conflict.'),
                  choice('first_ownership', 'Clarify intended ownership.', 'joint_tenants', 'tenants_in_common'),
                  (('first_bps', 'second_bps', 'first_ownership'),
                   lambda a, b, mode: (a == b == 0 if mode == 'joint_tenants' else a > 0 and b > 0 and a + b == 10000),
                   'Check intended shares. Use zero for both fields where no separate shares are specified for joint tenants.')),
    'RP04': route('Mortgaged purchase', 'mortgage', FUNDED, 'refer incentive to lender',
                  same('cashback_pence', 'disclosed_cashback_pence', 'Cashback differs from the lender disclosure.'),
                  same('offer_lender_id', 'notified_lender_id', 'Disclosure and offer lenders differ.')),
    'RP05': route('Chain sale', 'exchange', ('seller',), 'reconcile chain authority',
                  same('sale_date', 'chain_date', 'Linked completion dates diverge.'),
                  same('sale_date', 'authorised_date', 'Client authority covers a different date.')),
    'RP06': route('New build', 'contract', ALL, 'match certificate to plan',
                  same('developer_plot_id', 'warranty_plot_id', 'Warranty identifies a different plot.'),
                  same('developer_revision', 'contract_revision', 'Contract and developer plan revisions differ.'),
                  same('planning_phase', 'development_phase', 'Planning evidence covers a different phase.'),
                  choice('planning_conditions', 'Check outstanding planning conditions.', 'discharged', 'no_conditions'),
                  ordered('target_date', 'longstop_date', 'Proposed completion is after the recorded longstop.')),
    'RP07': route('Developer sale', 'searches', ALL, 'review adoption arrangements',
                  same('road_phase', 'adoption_phase', 'Adoption evidence relates to a different phase.'),
                  choice('road_works', 'Road works are unfinished.', 'complete'),
                  choice('road_record', 'Check road adoption, access and maintenance evidence.',
                         'adoption_record', 'private_access_and_maintenance_deed')),
    'RP08': route('Shared ownership', 'leasehold', ALL, 'verify share and price',
                  same('purchase_bps', 'provider_bps', 'Provider and purchase shares differ.'),
                  (('existing_bps', 'purchase_bps', 'retained_bps'),
                   lambda a, b, c: b > 0 and a + b + c == 10000, 'Reconcile existing, acquired and retained shares.'),
                  (('valuation_pence', 'purchase_bps', 'share_price_pence'),
                   lambda v, b, p: v > 0 and p > 0 and v * b == p * 10000,
                   'Check the stated price against the pro rata valuation and any adjustments.')),
    'RP09': route('Shared ownership resale', 'leasehold', ALL, 'obtain provider response',
                  ordered('nomination_start_date', 'nomination_end_date', 'Nomination period is reversed.'),
                  same('lease_provider_id', 'resale_provider_id', 'Response issuer differs from lease provider.'),
                  choice('provider_response', 'Check resale restrictions and provider permission.',
                         'nomination_approved', 'open_market_approved')),
    'RP10': route('Right to Buy', 'title', ALL, 'check consent and discount',
                  same('restriction_ref', 'consent_ref', 'Consent scope differs from disposal restriction.'),
                  same('discount_pence', 'discount_statement_pence', 'Reconcile the discount against the statement.')),
    'RP11': route('Transfer of equity', 'tax', ALL, 'route consideration review',
                  (('cash_pence', 'assumed_debt_pence', 'reported_consideration_pence'),
                   lambda cash, debt, total: cash + debt == total, 'Cash and assumed debt differ from recorded consideration.'),
                  (('cash_pence', 'assumed_debt_pence'), lambda cash, debt: cash > 0 or debt == 0,
                   'Refer debt assumption without cash for individual consideration review.')),
    'RP12': route('Matrimonial transfer', 'mortgage', ALL, 'obtain release route',
                  same('order_party_id', 'released_party_id', 'Release and order concern different parties.'),
                  same('order_title', 'mortgage_release_title', 'Release does not cover the ordered title.')),
    'RP13': route('Remortgage', 'mortgage', FUNDED, 'reconcile parties',
                  same('borrower_id', 'proprietor_id', 'Borrower differs from registered proprietor.'),
                  same('remortgage_title', 'security_title', 'Security and remortgage titles differ.')),
    'RP14': route('Buy to let', 'leasehold', FUNDED, 'obtain permission evidence',
                  same('sublet_unit_id', 'permission_unit_id', 'Permission covers a different unit.'),
                  choice('sublet_terms', 'Confirm subletting authority against the lease.', 'permitted', 'written_consent')),
    'RP15': route('Possession sale', 'contract', ALL, 'report missing information',
                  choice('title_guarantee', 'Refer limited or missing title guarantee for review.', 'full'),
                  same('sale_authority_title', 'possession_title', 'Possession and sale authority differ.')),
    'RP16': route('Gift deposit', 'aml', FUNDED, 'refer loan classification',
                  same('gift_pence', 'donor_transfer_pence', 'Gift amount differs from donor transfer.'),
                  choice('repayment_terms', 'Donor terms require loan classification review.', 'no_repayment'),
                  choice('donor_interest', 'Check donor rights and interests.', 'none')),
    'RP17': route('Joint lender matter', 'intake', FUNDED, 'split access and tasks',
                  (('buyer_workspace_id', 'lender_workspace_id'), ne, 'Separate instructions share a workspace.'),
                  (('buyer_team_id', 'lender_team_id'), ne, 'Separate instructions share a task owner.')),
    'RP18': route('Occupier', 'mortgage', FUNDED, 'obtain occupancy evidence',
                  same('occupier_id', 'offer_occupier_id', 'Adult occupier omitted or mismatched on the offer.'),
                  same('occupancy_address_id', 'offer_address_id', 'Occupation evidence relates to a different address.')),
    'RP19': route('Unknown boundary', 'title', ALL, 'seek measured evidence',
                  same('fence_line_id', 'plan_line_id', 'Fence and plan lines differ.'),
                  same('plan_line_id', 'survey_line_id', 'Measured line does not match plan.')),
    'RP20': route('Insurance', 'exchange', ALL, 'check contract wording',
                  ordered('cover_start_date', 'risk_date', 'Insurance starts after recorded risk transfer.'),
                  ordered('risk_date', 'cover_end_date', 'Insurance ends before recorded risk transfer.')),
    'RP21': route('Unregistered purchase', 'title', ALL, 'obtain chain evidence',
                  same('previous_grantee_id', 'next_grantor_id', 'The chain has a missing ownership link.'),
                  ordered('previous_deed_date', 'next_deed_date', 'Successive deeds are out of order.')),
    'RP22': route('First registration', 'registration', ALL, 'verify extent before FR1',
                  same('deed_extent_id', 'application_extent_id', 'Application extent differs from the deed.'),
                  same('deed_extent_id', 'survey_extent_id', 'Survey extent differs from the deed.')),
    'RP23': route('Equity release', 'cdd', FUNDED, 'record separate advice route',
                  choice('capacity_record', 'Escalate capacity concern for specialist review.', 'no_concern_recorded'),
                  (('adviser_id', 'provider_adviser_id'), ne, 'Separate advice arrangements need review.')),
    'RP24': route('Help to Buy', 'precompletion', ALL, 'refresh redemption',
                  ordered('estimate_date', 'completion_date', 'Estimate postdates proposed completion.'),
                  ordered('completion_date', 'expires_date', 'Redemption estimate expired before proposed completion.'),
                  same('assistance_ref', 'estimate_ref', 'Estimate relates to different assistance.')),
    'RP25': route('Commonhold', 'title', ALL, 'request current documents',
                  same('community_id', 'statement_community_id', 'Statement does not identify the community.'),
                  same('current_edition', 'statement_edition', 'Community statement edition differs from current record.')),
}


_CHECKS = {key: spec.pop('checks') for key, spec in ROUTES.items()}


def _valid(key, value):
    if key.endswith('_pence'):
        return type(value) is int and value >= 0
    if key.endswith('_bps'):
        return type(value) is int and 0 <= value <= 10000
    if not isinstance(value, str) or not value or value.strip() != value or not value.isprintable():
        return False
    if key.endswith('_date'):
        try:
            return date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    return value.casefold() not in {'unconfirmed', 'pending', 'unknown', 'unreadable', 'not provided',
                                    'unverified', 'disputed', 'missing', 'n/a', 'null', 'tbc', 'tbd', '-'}


def evaluate(route_id: str, facts: dict) -> list[str]:
    """Return outstanding checks without echoing private source values."""
    if not isinstance(route_id, str) or route_id not in ROUTES:
        raise ValueError('Unsupported residential route')
    spec = ROUTES[route_id]
    if not isinstance(facts, dict):
        return ['Supply a structured residential fact record.']
    concerns = []
    if set(facts).difference(spec['required']):
        concerns.append('Unexpected residential fields. Check the selected route.')
    invalid = {key for key in spec['required'] if not _valid(key, facts.get(key))}
    concerns.extend('Missing or invalid ' + key.replace('_', ' ') + '.' for key in spec['required'] if key in invalid)
    for keys, compare, message in _CHECKS[route_id]:
        if invalid.isdisjoint(keys) and not compare(*(facts[k] for k in keys)):
            concerns.append(message)
    return concerns
