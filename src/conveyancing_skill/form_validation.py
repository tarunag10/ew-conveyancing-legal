"""Conservative structural checks for selected prescribed-form fields.

These checks do not establish that an address is genuine, that the form is
properly completed overall, or that a transaction is ready for registration.
"""
from __future__ import annotations

from typing import Any


def validate_tr1_panel6(addresses: Any) -> list[str]:
    """Validate one transferee's TR1 panel 6 address set.

    Each address is ``{"type": "postal"|"uk_dx"|"email", "value": ...}``.
    A postal entry may have ``care_of: true``; a DX entry requires
    ``uk_dx_confirmed: true`` to represent confirmation that it is a UK DX
    box at a provider HMLR accepts. Call once per transferee.
    """
    errors: list[str] = []
    if not isinstance(addresses, list):
        return ["Panel 6 addresses must be supplied as a list for each transferee."]
    if not addresses:
        return ["Panel 6 requires at least one address for each transferee."]
    if len(addresses) > 3:
        errors.append("Panel 6 allows no more than three addresses per transferee.")

    postal_count = 0
    for index, address in enumerate(addresses, start=1):
        prefix = f"Address {index}: "
        if not isinstance(address, dict):
            errors.append(prefix + "must be an object with a type and value.")
            continue
        kind = address.get("type")
        value = address.get("value")
        if not isinstance(kind, str) or kind not in {"postal", "uk_dx", "email"}:
            errors.append(prefix + "type must be postal, uk_dx, or email.")
            continue
        if not isinstance(value, str) or not value.strip():
            errors.append(prefix + "must have a non-empty value.")
        if kind == "postal":
            if "care_of" in address and type(address["care_of"]) is not bool:
                errors.append(prefix + "care_of must be true or false.")
            postal_count += 1
        elif kind == "uk_dx" and address.get("uk_dx_confirmed") is not True:
            errors.append(prefix + "confirm that this is a UK DX box at a provider accepted by HM Land Registry.")
        elif kind == "email" and (not isinstance(value, str) or "@" not in value):
            errors.append(prefix + "must be a valid email address.")

    if postal_count == 0:
        errors.append("At least one address per transferee must be postal; a care-of address may be used as that postal address.")
    return errors
