"""Minimal certified lazy fine-grid solver (STEP 06–08)."""

from .certificate_checker import check_certificate, check_result
from .certificate_format import build_certificate
from .contracts import CertifiedRequest, CertifiedResult, SolveMode
from .dynamic_repair import DynamicCertifiedSession
from .resource_envelopes import BOUND_BASELINE, BOUND_SITE_TIME
from .solver import solve

__all__ = [
    "CertifiedRequest",
    "CertifiedResult",
    "SolveMode",
    "solve",
    "BOUND_BASELINE",
    "BOUND_SITE_TIME",
    "build_certificate",
    "check_certificate",
    "check_result",
    "DynamicCertifiedSession",
]
