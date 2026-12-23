"""Limited non-residential arithmetic. All figures require current specialist review."""
from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_UP

CHECKED = '2026-12-23'
# Lower thresholds in pounds, marginal percentages. Supported window is narrower than law.
RATES = {
    'England': {
        'regime': 'SDLT',
        'source': 'https://www.gov.uk/stamp-duty-land-tax/nonresidential-and-mixed-rates',
        'lease_source': 'https://www.gov.uk/hmrc-internal-manuals/stamp-duty-land-tax-manual/sdltm13080',
        'premium': [(0, 0), (150000, 2), (250000, 5)],
        'rent': [(0, 0), (150000, 1), (5000000, 2)]},
    'Wales': {
        'regime': 'LTT',
        'source': 'https://www.gov.wales/land-transaction-tax-rates-and-bands',
        'lease_source': 'https://www.gov.wales/land-transaction-tax-leases-technical-guidance',
        'premium': [(0, 0), (225000, 1), (250000, 5), (1000000, 6)],
        'rent': [(0, 0), (225000, 1), (2000000, 2)]},
}


def iso(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def money(value):
    return type(value) is int and 0 <= value <= 10**16


def bands(base, table):
    rows = []
    for threshold, rate in reversed(table):
        portion = max(0, base - threshold * 100)
        rows.append(dict(above_pence=threshold * 100, rate_percent=rate, portion_pence=portion,
                         raw_tax_pence=str(Decimal(portion) * rate / 100)))
        base -= portion
    return dict(bands=rows[::-1], raw_tax_pence=str(sum(Decimal(r['raw_tax_pence']) for r in rows)))


def assess(f, jurisdiction, findings):
    """Calculate before return rounding. No assumed zero for an absent input."""
    detail = dict(illustrative=True, current_confirmation_required=True, checked=CHECKED)
    if jurisdiction not in ('England', 'Wales') or f.get('extent') != jurisdiction:
        findings.append('Confirm a single matching tax jurisdiction.')
        return detail
    table = RATES[jurisdiction]
    detail.update({k: table[k] for k in ('regime', 'source', 'lease_source')})
    expected = {'property': 'non_residential', 'vat': 'no_vat', 'relief': 'none',
                'linked': False, 'prior_lease': False, 'debt_pence': 0, 'complexities': []}
    for key, value in expected.items():
        if type(f.get(key)) is not type(value) or f[key] != value:
            findings.append('Specialist review required for ' + key)
    fields = {'extent', 'transaction_date', 'effective_date', 'notification_date', 'premium_pence',
              'annual_rents_pence', 'kind', 'whole_years', 'rent_basis', *expected}
    if set(f) != fields:
        findings.append('Missing or unsupported tax fields.')
    if not all(iso(f.get(k)) and '2022-01-01' <= f[k] <= CHECKED for k in ('effective_date', 'transaction_date')):
        findings.append('Transaction or effective date outside the supported example window.')
    if f.get('notification_date') is not None and not iso(f['notification_date']):
        findings.append('Check the actual notification date.')
    premium, rents, term = (f.get(k) for k in ('premium_pence', 'annual_rents_pence', 'whole_years'))
    if not money(premium) or type(term) is not int or not isinstance(rents, list) or not all(map(money, rents)):
        findings.append('Expected exact non-negative pence and whole years.')
        return detail
    if f.get('kind') == 'freehold':
        if term or rents or f.get('rent_basis') != 'none':
            findings.append('Unexpected lease data for freehold.')
    elif f.get('kind') == 'new_lease':
        if not 1 <= term <= 999 or len(rents) != term or f.get('rent_basis') != 'fixed_full_year_steps':
            findings.append('Review partial, variable or uncertain rental periods.')
        if jurisdiction == 'Wales' and premium and any(rents):
            findings.append('Review Welsh relevant rent before pricing the premium.')
    else:
        findings.append('Unsupported transaction route.')
    if findings:
        return detail
    with localcontext() as ctx:
        ctx.prec = 42
        stream = rents[:5] + ([max(rents[:5])] * (term - 5) if term > 5 else [])
        npv = sum((Decimal(v) / Decimal('1.035') ** i for i, v in enumerate(stream, 1)), Decimal(0))
        pence = int(npv.to_integral_value(rounding=ROUND_HALF_UP))
        detail.update(premium_pence=premium, premium=bands(premium, table['premium']),
                      npv_pence=pence, rent=bands(pence, table['rent']), discount_factor='1.035',
                      contractual_pence=rents, npv_stream_pence=stream, effective_date=f['effective_date'],
                      transaction_date=f['transaction_date'], notification_date=f['notification_date'],
                      rounding='NPV rounded once to nearest penny. Raw band results before return rounding.')
    return detail
