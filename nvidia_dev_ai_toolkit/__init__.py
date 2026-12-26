"""NVIDIA Dev AI Toolkit — Samus's harness-layer dev engine.

Fuses the NVIDIA skill library, the Cloudflare Workers AI grunt
route, and the blueprint pattern library into one routed system,
presented to Aurora PPE (Cell-DNA's dispatcher) as a specialist SPE.
"""

from .dispatch import (ENGINE_NAME, TASK_KINDS, classify, execute_step,
                       make_spe, register_with_aurora,
                       UnknownTaskKindError)
from .patterns import PATTERN_INDEX, attach as attach_pattern
from .skill_router import build_index, load_index, query

__all__ = [
    "ENGINE_NAME", "TASK_KINDS", "classify", "execute_step",
    "make_spe", "register_with_aurora", "UnknownTaskKindError",
    "PATTERN_INDEX", "attach_pattern",
    "build_index", "load_index", "query",
]
