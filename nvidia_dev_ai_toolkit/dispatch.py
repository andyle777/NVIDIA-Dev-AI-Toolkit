"""Aurora dispatch interface — the fusion seam.

Aurora is the PPE (dispatcher) of Andy's Cell-DNA architecture:
MOTHER = memory, Aurora = dispatch. The NVIDIA Dev AI Toolkit fuses with
her from the ENGINE side — Cell-DNA's core is never patched. The
engine presents itself exactly the way Aurora's contract (read from
~/workspace/cell-dna/aurora_ppe.py and dispatcher.py, 26 Dec 2026)
expects a specialist to present:

  * An SPE is dispatcher.SPE(name, specialisations, handler) where
    handler(payload: dict) -> result, and payloads are
    JSON-serialisable dicts.
  * Aurora.register(spe) routes each specialisation kind -> SPE name
    (first registrant wins) and journals the route.
  * Aurora.submit(kind, payload) validates at intake — kind a
    non-empty string, payload a JSON-serialisable dict, kind present
    in the routing table — and refuses loudly (UnknownKindError)
    BEFORE anything is appended. Aurora does not broadcast.
  * Aurora.dispatch(task_id, task_addr) serves the task and returns
    the dispatch record; Aurora.start_job([{kind, payload}, ...])
    fans compound jobs out across SPEs.

This module mirrors that intake law for its own planning API
(validate first, refuse loudly, plans are JSON-serialisable dicts),
classifies dev tasks into engine steps, and provides the SPE factory
+ registration helper so Aurora can route NVIDIA dev work to the
engine as one of her specialists.
"""

import json
import os
import sys

from . import patterns as _patterns
from .gateway import GatewayClient
from .skill_router import build_index, load_index, query as route_query

ENGINE_NAME = "NvidiaDevAIToolkit"

KIND_SKILL_ROUTE = "nvidia.skill_route"
KIND_GATEWAY_BULK = "nvidia.gateway_bulk"
KIND_PATTERN_ATTACH = "nvidia.pattern_attach"
KIND_DEV_PLAN = "nvidia.dev_plan"

TASK_KINDS = frozenset(
    (KIND_SKILL_ROUTE, KIND_GATEWAY_BULK, KIND_PATTERN_ATTACH,
     KIND_DEV_PLAN))

GEARS = ("CRUISE", "BOOST", "DOCKED")

_HERE = os.path.dirname(os.path.abspath(__file__))
_INDEX_PATH = os.path.join(os.path.dirname(_HERE), "skill_index.json")
_CELL_DNA = os.path.expanduser("~/workspace/cell-dna")

_index_cache = None


class UnknownTaskKindError(ValueError):
    """Mirror of Aurora's UnknownKindError: a kind with no route is
    refused at intake, never broadcast, never silently dropped."""


def _index():
    global _index_cache
    if _index_cache is None:
        if os.path.isfile(_INDEX_PATH):
            _index_cache = load_index(_INDEX_PATH)
        else:
            _index_cache = build_index()
    return _index_cache


def _validate_task(task):
    """Aurora's intake law, applied to an engine task spec."""
    if not isinstance(task, dict):
        raise ValueError(
            f"task must be a dict, got {type(task).__name__}")
    description = task.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("task 'description' must be a non-empty string")
    try:
        json.dumps(task)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"task is not JSON-serialisable: {exc}") from exc
    kind_hint = task.get("kind_hint")
    if kind_hint is not None and kind_hint not in TASK_KINDS:
        raise UnknownTaskKindError(
            f"kind_hint '{kind_hint}' has no route: the engine serves "
            f"{sorted(TASK_KINDS)} and does not broadcast")
    return task


def classify(task, gear="CRUISE"):
    """Classify one dev task into a dispatch plan.

    task: {"description": str,
           "bulk": bool        — cheap, checkable grunt work in volume
           "private": bool     — carries private context
           "pattern": str      — optional pattern-library name
           "kind_hint": str    — optional, must be a TASK_KINDS member}

    Returns a JSON-serialisable plan: ordered steps of
    {kind, payload, route} plus gear and rationale. Gearbox law:
    CRUISE = local skills only, no gateway spend; BOOST = gateway
    bulk + parallel routes allowed; DOCKED = background jobs only,
    so interactive steps are refused loudly.
    """
    gear = gear.upper()
    if gear not in GEARS:
        raise ValueError(f"gear must be one of {GEARS}, got {gear!r}")
    _validate_task(task)
    description = task["description"]
    bulk = bool(task.get("bulk"))
    private = bool(task.get("private"))
    steps = []
    rationale = []

    if gear == "DOCKED":
        raise ValueError(
            "DOCKED gear runs background jobs only: interactive dev "
            "dispatch is refused, not queued silently")

    if task.get("pattern"):
        record = _patterns.attach(task["pattern"])  # raises if unknown
        steps.append({"kind": KIND_PATTERN_ATTACH,
                      "payload": {"pattern": record},
                      "route": "local"})
        rationale.append(
            f"pattern '{task['pattern']}' attached from the library "
            f"({record['source']})")

    steps.append({"kind": KIND_SKILL_ROUTE,
                  "payload": {"description": description},
                  "route": "local"})
    rationale.append("skill route is always local and decisive: the "
                     "matching playbook is read before any work")

    if bulk and private:
        steps.append({"kind": KIND_DEV_PLAN,
                      "payload": {"description": description,
                                  "mode": "decisive-local"},
                      "route": "local"})
        rationale.append(
            "bulk work carrying private context NEVER crosses the "
            "gateway route (combined-skill rule 3): it stays "
            "decisive-local regardless of gear")
    elif bulk and gear == "BOOST":
        steps.append({"kind": KIND_GATEWAY_BULK,
                      "payload": {"description": description},
                      "route": "gateway"})
        rationale.append(
            "BOOST gear: bulk grunt work may ride the Workers AI "
            "route; output returns untrusted and is checked locally")
    elif bulk:
        steps.append({"kind": KIND_DEV_PLAN,
                      "payload": {"description": description,
                                  "mode": "local-batch"},
                      "route": "local"})
        rationale.append(
            "CRUISE gear: no gateway spend — bulk work is batched "
            "locally instead")

    return {"engine": ENGINE_NAME, "gear": gear,
            "task": {"description": description, "bulk": bulk,
                     "private": private,
                     "pattern": task.get("pattern")},
            "steps": steps, "rationale": rationale}


# -- Step execution (local steps run; gateway spend stays gated) -----

def execute_step(step, execute_gateway=False):
    """Execute one plan step.

    skill_route and pattern_attach run locally and deterministically.
    gateway_bulk is prepared through the guarded client in dry-run
    unless execute_gateway=True is passed explicitly — planning a
    gateway call never spends neurons by itself.
    """
    kind = step["kind"]
    payload = step["payload"]
    if kind == KIND_SKILL_ROUTE:
        hits = route_query(_index(), payload["description"], limit=5)
        return {"kind": kind, "candidates": hits}
    if kind == KIND_PATTERN_ATTACH:
        return {"kind": kind, "pattern": payload["pattern"]}
    if kind == KIND_GATEWAY_BULK:
        client = GatewayClient(dry_run=not execute_gateway)
        result = client.run_bulk(payload["description"], route="direct")
        return {"kind": kind, "gateway": result}
    if kind == KIND_DEV_PLAN:
        return {"kind": kind, "mode": payload.get("mode"),
                "note": "decisive work is planned here and executed "
                        "by Samus under the attached pattern, not by "
                        "the gateway route"}
    raise UnknownTaskKindError(
        f"step kind '{kind}' has no route in the engine")


def _engine_handler(payload):
    """The SPE handler. Module-level on purpose: Cell-DNA's SPE
    contract requires a module-level function for process execution
    eligibility, and a plain function keeps the seam honest in
    thread mode too.

    Payload law (mirrors Aurora's): a JSON-serialisable dict carrying
    "engine_kind" (one of TASK_KINDS) and "task" (the task spec).
    Returns the step result or, for nvidia.dev_plan, the full plan
    with its local steps executed.
    """
    if not isinstance(payload, dict):
        raise ValueError("engine payload must be a dict")
    kind = payload.get("engine_kind", KIND_DEV_PLAN)
    if kind not in TASK_KINDS:
        raise UnknownTaskKindError(
            f"engine_kind '{kind}' has no route: {sorted(TASK_KINDS)}")
    task = payload.get("task") or {}
    gear = payload.get("gear", "CRUISE")
    if kind == KIND_DEV_PLAN:
        plan = classify(task, gear=gear)
        results = []
        for step in plan["steps"]:
            if step["kind"] == KIND_GATEWAY_BULK:
                results.append({"kind": step["kind"],
                                "executed": False,
                                "note": "gateway spend is gated: "
                                        "planned, not executed, at "
                                        "plan time"})
            else:
                results.append(execute_step(step))
        return {"plan": plan, "results": results}
    step = {"kind": kind,
            "payload": {"description": task.get("description", "")}
            if kind in (KIND_SKILL_ROUTE, KIND_GATEWAY_BULK)
            else {"pattern": _patterns.attach(task["pattern"])}
            if kind == KIND_PATTERN_ATTACH
            else {"description": task.get("description", ""),
                  "mode": "decisive-local"},
            "route": "local"}
    return execute_step(step)


def make_spe():
    """Build the engine as a real Cell-DNA SPE (dispatcher.SPE).

    Imports Cell-DNA read-only from its own directory; writes nothing
    there. The SPE registers for all four engine task kinds.
    """
    if _CELL_DNA not in sys.path:
        sys.path.insert(0, _CELL_DNA)
    from dispatcher import SPE  # Cell-DNA's own SPE class
    return SPE(ENGINE_NAME, set(TASK_KINDS), _engine_handler)


def register_with_aurora(aurora):
    """Register the engine with an Aurora PPE instance.

    After this call Aurora routes the four nvidia.* kinds to
    NvidiaDevAIToolkit and journals the routes on her own strand —
    dispatch stays hers; the engine is one of her specialists.
    Returns the SPE so the caller can inspect the registration.
    """
    spe = make_spe()
    aurora.register(spe)
    return spe
