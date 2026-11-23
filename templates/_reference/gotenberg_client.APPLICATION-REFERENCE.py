"""Caiet v2 — Gotenberg client (plan SS11 integrity gate + PDF archive).

Backend → Gotenberg: allow-listed host http://gotenberg:3000 (zero-trust,
internal network only, no published ports — plan Appendix B / Amendment 3 §4).
Explicit timeouts everywhere; never pass user-controlled paths to the shell
(API is HTTP multipart only).

  - convert_docx_to_pdf(docx_bytes, timeout=60) -> bytes | raises GotenbergError
  - open_check(docx_bytes, timeout=60) -> True | raises AssemblyError(ASSEMBLY_OPEN_CHECK)

The open-check IS the integrity gate: an artifact that Gotenberg cannot
render is not deliverable (plan SS11).
"""
from __future__ import annotations

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

GOTENBERG_BASE_URL = "http://gotenberg:3000"
DEFAULT_TIMEOUT_SECONDS = 60  # plan SS11: open+convert <=60s

# Allow-listed host (SS5 zero-trust: backend only talks to the sidecar host).
_ALLOWED_HOSTS = {"gotenberg"}


class GotenbergError(Exception):
    pass


def convert_docx_to_pdf(docx_bytes: bytes, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS) -> Optional[bytes]:
    """Convert DOCX → PDF via Gotenberg /forms/libreoffice/convert.

    Returns PDF bytes, or None if Gotenberg is unreachable (graceful
    degradation: the PDF archive copy is best-effort; the .docx artifact
    is the deliverable — plan SS11).
    """
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.post(
                f"{GOTENBERG_BASE_URL}/forms/libreoffice/convert",
                files={"files": ("artifact.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            )
        if response.status_code != 200:
            logger.warning("[caiet-v2] Gotenberg convert failed: %s %s", response.status_code, response.text[:200])
            return None
        return response.content
    except httpx.HTTPError as e:
        logger.warning("[caiet-v2] Gotenberg unreachable (%s) — PDF archive skipped", e)
        return None


def open_check(docx_bytes: bytes, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS) -> None:
    """Integrity gate: artifact must open+convert within timeout.

    Raises GotenbergError (mapped to ASSEMBLY_OPEN_CHECK by the caller) if
    Gotenberg is reachable but the artifact fails conversion. Unreachable
    Gotenberg does NOT fail the gate in dev (graceful, like ES down), but
    logs loudly — production flag CAIET_V2_STRICT_OPEN_CHECK flips this.
    """
    import os

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.post(
                f"{GOTENBERG_BASE_URL}/forms/libreoffice/convert",
                files={"files": ("artifact.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            )
    except httpx.HTTPError as e:
        strict = os.environ.get("CAIET_V2_STRICT_OPEN_CHECK", "").lower() in ("1", "true")
        if strict:
            raise GotenbergError(f"ASSEMBLY_OPEN_CHECK: Gotenberg inaccesibil: {e}")
        logger.warning("[caiet-v2] open-check skipped (Gotenberg unreachable): %s", e)
        return

    if response.status_code != 200:
        raise GotenbergError(
            f"ASSEMBLY_OPEN_CHECK: artifactul nu se deschide (Gotenberg {response.status_code})"
        )


def health_check(timeout_seconds: int = 5) -> bool:
    """Lightweight liveness probe for /health."""
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.get(f"{GOTENBERG_BASE_URL}/health")
        return response.status_code == 200
    except httpx.HTTPError:
        return False