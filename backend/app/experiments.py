"""Server-driven experiments. One today: which text preparation an app install gets."""

import hashlib

from app.textprep import Variant


def assign_variant(install_id: str) -> Variant:
    """The text-preparation variant for an app install: stable for the install, 50/50 overall.

    The experiment's name is hashed in with the id, so a later experiment splits installs
    independently of this one.
    """
    digest = hashlib.sha256(f"text_prep:{install_id}".encode()).digest()
    return Variant.API if digest[0] % 2 else Variant.RULES
