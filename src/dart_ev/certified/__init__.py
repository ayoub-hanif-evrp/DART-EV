"""Minimal certified lazy fine-grid solver (STEP 06)."""

from .contracts import CertifiedRequest, CertifiedResult, SolveMode
from .solver import solve

__all__ = ["CertifiedRequest", "CertifiedResult", "SolveMode", "solve"]
