"""Minimal certified lazy fine-grid solver (STEP 06–08 / 14R-B)."""

from .certificate_checker import check_certificate, check_result
from .certificate_format import build_certificate
from .contracts import CertifiedRequest, CertifiedResult, SolveMode
from .dynamic_repair import DynamicCertifiedSession
from .implicit_model import ImplicitFineGridModel, make_implicit_from_view
from .resource_envelopes import BOUND_BASELINE, BOUND_SITE_TIME, BOUND_SPATIAL
from .solver import solve, solve_model

__all__ = [
    "CertifiedRequest",
    "CertifiedResult",
    "SolveMode",
    "solve",
    "solve_model",
    "ImplicitFineGridModel",
    "make_implicit_from_view",
    "BOUND_BASELINE",
    "BOUND_SITE_TIME",
    "BOUND_SPATIAL",
    "build_certificate",
    "check_certificate",
    "check_result",
    "DynamicCertifiedSession",
]
