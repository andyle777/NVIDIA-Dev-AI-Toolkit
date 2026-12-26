"""Pattern index for the NVIDIA Dev AI Toolkit.

The canonical text lives in ../patterns.md (one citable file). This
module is the machine-readable index the dispatcher attaches patterns
by; a test asserts every indexed pattern is present in patterns.md,
so the two cannot silently drift apart.
"""

import os

PATTERNS_MD = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "patterns.md")

PATTERN_INDEX = {
    "desired-state-plan-apply": {
        "title": "Desired-State Plan/Apply",
        "source": "NVIDIA/NemoClaw",
        "when": "Any change to a standing system, config, or harness "
                "layer that must be reviewable before it lands.",
    },
    "governed-lifecycle": {
        "title": "Governed Lifecycle (Propose → Govern → Approve → "
                 "Execute → Observe)",
        "source": "NVIDIA-AI-Blueprints/Multi-Agent-Intelligent-Warehouse",
        "when": "An agent's action changes real state — files, money, "
                "messages, deployments.",
    },
    "trace-eval-loop": {
        "title": "Trace → Eval Loop",
        "source": "NVIDIA-AI-Blueprints/nemoclaw-community",
        "when": "Improving a standing agent/harness from evidence of "
                "its own failures; pairs with a frozen task set and a "
                "sealed held-out subset.",
    },
    "data-flywheel": {
        "title": "Data Flywheel (Teacher → Distil → Evaluate → Deploy)",
        "source": "NVIDIA-AI-Blueprints/ai-model-distillation-for-financial-data",
        "when": "A repeated, patterned workload is served by an "
                "expensive model and production logs exist.",
    },
    "deterministic-retrieval": {
        "title": "Deterministic Retrieval + Computed-Not-Generated Totals",
        "source": "NVIDIA-AI-Blueprints/retail-shopping-assistant",
        "when": "Numbers or retrieval results will be acted on; "
                "figures are calculated, not narrated.",
    },
    "propose-validate-revert": {
        "title": "Propose → Validate → Revert",
        "source": "bubbleran/Telco-Network-Configuration",
        "when": "Tuning parameters on a live system where the change "
                "is reversible and a measurable baseline exists.",
    },
}


class UnknownPatternError(KeyError):
    """Raised when a work order names a pattern the library lacks."""


def attach(pattern_name):
    """Return the citable pattern record for a work order."""
    try:
        record = PATTERN_INDEX[pattern_name]
    except KeyError:
        raise UnknownPatternError(
            f"pattern '{pattern_name}' is not in the library: "
            f"known patterns are {sorted(PATTERN_INDEX)}") from None
    return {"pattern": pattern_name, **record, "doc": PATTERNS_MD}
