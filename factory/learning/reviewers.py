"""Verified-reviewer registry for training admission (F04 trust gap).

A nonempty ``reviewer`` string does not establish authority, and a nonempty
``evidence`` string does not establish validity. Corrections become SFT
targets only when:

1. the reviewer identity appears in the verified registry with an authorized
   role (agronomist / subject_expert / extension_officer), AND
2. the evidence is a well-formed https URL on an institutional allowlist
   (ICAR / government / university / DOI) — recorded as format-accepted,
   never as truth-verified, AND
3. training consent was explicitly granted (checked in delta.py).

Trust model (stated, not implied): ``auth_mode="registry_allowlist"`` means
a human operator vetted these identities out of band. It is NOT cryptographic
authentication. Signed review tokens are still required before unattended
operation; every admitted row carries ``review_auth_mode`` in its lineage so
downstream consumers know the trust level. The registry ships EMPTY
(fail-closed): with no verified reviewers, all corrections quarantine.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_REGISTRY = REPO_ROOT / "factory" / "learning" / "reviewers.json"

AUTHORIZED_ROLES = {"agronomist", "subject_expert", "extension_officer"}

# Institutional hosts whose publications may back a correction. Subdomains
# match (e.g. kvk.icar.gov.in). This checks provenance shape, not truth.
EVIDENCE_HOSTS = (
    "icar.gov.in",
    "data.gov.in",
    "agricoop.nic.in",
    "agmarknet.gov.in",
    "mausam.imd.gov.in",
    "farmer.gov.in",
    "doi.org",
)


def _host_allowed(host: str) -> bool:
    h = (host or "").lower().rstrip(".")
    if not h:
        return False
    for allowed in EVIDENCE_HOSTS:
        if h == allowed or h.endswith("." + allowed):
            return True
    # Agricultural universities / education (.ac.in, .edu) publish
    # package-of-practice guidance; accept the domain class explicitly.
    if h.endswith(".ac.in") or h.endswith(".edu"):
        return True
    return False


def registry_path() -> Path:
    override = os.environ.get("KRUSHI_REVIEWERS")
    return Path(override) if override else DEFAULT_REGISTRY


@lru_cache(maxsize=4)
def load_registry(path: str | None = None) -> dict[str, Any]:
    """Load the reviewer registry; missing/invalid file means NO reviewers."""
    p = Path(path) if path else registry_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"auth_mode": "registry_allowlist", "reviewers": {}}


def reviewer_role(name: str | None, *, registry: dict[str, Any] | None = None) -> str | None:
    """Authorized role for a reviewer identity, or None if not verified."""
    if not name or not str(name).strip():
        return None
    reg = registry if registry is not None else load_registry()
    entry = (reg.get("reviewers") or {}).get(str(name).strip())
    if not isinstance(entry, dict):
        return None
    if entry.get("revoked"):
        return None
    role = str(entry.get("role") or "").strip()
    return role if role in AUTHORIZED_ROLES else None


def is_verified_reviewer(name: str | None, *, registry: dict[str, Any] | None = None) -> bool:
    return reviewer_role(name, registry=registry) is not None


def evidence_status(url: str | None) -> str:
    """Classify correction evidence: accepted shape vs rejected.

    Returns "format_accepted_unverified" (never "verified" — offline code
    cannot establish truth) or a "rejected:*" reason.
    """
    if not url or not str(url).strip():
        return "rejected:missing"
    try:
        parts = urlparse(str(url).strip())
    except Exception:
        return "rejected:unparseable"
    if parts.scheme.lower() != "https":
        return "rejected:not_https"
    if not _host_allowed(parts.hostname or ""):
        return "rejected:host_not_allowlisted"
    return "format_accepted_unverified"
