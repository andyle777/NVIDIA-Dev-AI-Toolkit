"""Tests for the NVIDIA Dev AI Toolkit.

Run:  cd ~/workspace/nvidia-dev-ai-toolkit && python3 -m unittest discover -s tests -v

The Aurora integration test imports Cell-DNA READ-ONLY (bytecode
writing disabled) and points every Aurora file at a temp directory —
nothing is written inside ~/workspace/cell-dna/.
"""

import json
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nvidia_dev_ai_toolkit import dispatch, patterns, skill_router
from nvidia_dev_ai_toolkit.gateway import (GatewayClient, GatewayError,
                                       PrivateContextError)


class TestSkillRouter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = skill_router.build_index()

    def test_index_covers_library(self):
        folders = [d for d in os.listdir(skill_router.DEFAULT_LIBRARY)
                   if os.path.isfile(os.path.join(
                       skill_router.DEFAULT_LIBRARY, d, "SKILL.md"))]
        self.assertEqual(len(self.entries), len(folders))
        self.assertGreater(len(self.entries), 600)

    def test_cccl_entry_parsed(self):
        cccl = next(e for e in self.entries if e["name"] == "cccl")
        self.assertIn("Thrust", cccl["description"])
        self.assertIn("CUDA", cccl["families"])

    def test_query_cutile(self):
        hits = skill_router.query(
            self.entries, "tune a CuTile kernel for performance", limit=5)
        names = [h["name"] for h in hits]
        self.assertTrue(any(n.startswith("tilegym-") for n in names),
                        f"no tilegym skill in top 5: {names}")

    def test_query_doca_sha(self):
        hits = skill_router.query(
            self.entries, "DOCA SHA offload engine on BlueField", limit=5)
        names = [h["name"] for h in hits]
        self.assertTrue(any(n.startswith("doca-sha") for n in names),
                        f"no doca-sha skill in top 5: {names}")

    def test_query_portfolio(self):
        hits = skill_router.query(
            self.entries, "portfolio optimization with Mean-CVaR and cuOpt",
            limit=3)
        self.assertEqual(hits[0]["name"], "portfolio-optimization")

    def test_query_empty(self):
        self.assertEqual(skill_router.query(self.entries, ""), [])
        self.assertEqual(skill_router.query(self.entries, "   "), [])


class TestPatterns(unittest.TestCase):
    def test_index_matches_md(self):
        with open(patterns.PATTERNS_MD, encoding="utf-8") as fh:
            md = fh.read()
        for name, rec in patterns.PATTERN_INDEX.items():
            self.assertIn(rec["title"].split(" (")[0], md,
                          f"pattern {name} missing from patterns.md")
            self.assertIn(rec["source"], md)
            self.assertTrue(rec["when"])

    def test_attach_and_unknown(self):
        rec = patterns.attach("governed-lifecycle")
        self.assertEqual(rec["pattern"], "governed-lifecycle")
        with self.assertRaises(patterns.UnknownPatternError):
            patterns.attach("no-such-pattern")


class TestGatewayGuardrails(unittest.TestCase):
    def test_dry_run_argv_shape(self):
        client = GatewayClient(dry_run=True)
        out = client.run_bulk("summarise these scan findings")
        self.assertEqual(out["status"], "dry_run")
        argv = out["argv"]
        self.assertEqual(argv[1].endswith("cf_api.py"), True)
        self.assertEqual(argv[2], "ai-run")
        self.assertEqual(argv[3], client.account_id)
        self.assertTrue(argv[4].startswith("@cf/"))
        self.assertEqual(out["trusted"], False)

    def test_gateway_route_falls_back_to_direct(self):
        client = GatewayClient(dry_run=True)
        out = client.run_bulk("draft variants of this summary",
                              route="gateway")
        self.assertEqual(out["route"], "direct")
        self.assertIn("UNPROVEN", out["route_note"])

    def test_private_flag_refused(self):
        client = GatewayClient(dry_run=True)
        with self.assertRaises(PrivateContextError):
            client.run_bulk("anything", private=True)

    def test_private_markers_refused(self):
        client = GatewayClient(dry_run=True)
        with self.assertRaises(PrivateContextError):
            client.run_bulk("summarise the contents of MEMORY.md")
        with self.assertRaises(PrivateContextError):
            client.run_bulk("here is my api_key for the run")

    def test_oversize_refused(self):
        client = GatewayClient(dry_run=True)
        with self.assertRaises(GatewayError):
            client.run_bulk("x" * 30000)

    def test_non_cf_model_refused(self):
        with self.assertRaises(ValueError):
            GatewayClient(model="gpt-4")


class TestDispatchClassifier(unittest.TestCase):
    def test_cruise_bulk_stays_local(self):
        plan = dispatch.classify(
            {"description": "triage 400 scan findings", "bulk": True},
            gear="CRUISE")
        kinds = [s["kind"] for s in plan["steps"]]
        self.assertNotIn(dispatch.KIND_GATEWAY_BULK, kinds)
        self.assertIn(dispatch.KIND_SKILL_ROUTE, kinds)
        json.dumps(plan)  # Aurora intake law: plan is JSON-serialisable

    def test_boost_bulk_uses_gateway(self):
        plan = dispatch.classify(
            {"description": "triage 400 scan findings", "bulk": True},
            gear="BOOST")
        kinds = [s["kind"] for s in plan["steps"]]
        self.assertIn(dispatch.KIND_GATEWAY_BULK, kinds)

    def test_private_bulk_never_gateway_even_in_boost(self):
        plan = dispatch.classify(
            {"description": "summarise my notes", "bulk": True,
             "private": True}, gear="BOOST")
        kinds = [s["kind"] for s in plan["steps"]]
        self.assertNotIn(dispatch.KIND_GATEWAY_BULK, kinds)
        self.assertIn(dispatch.KIND_DEV_PLAN, kinds)

    def test_pattern_attach_step(self):
        plan = dispatch.classify(
            {"description": "change the harness config",
             "pattern": "desired-state-plan-apply"}, gear="CRUISE")
        self.assertEqual(plan["steps"][0]["kind"],
                         dispatch.KIND_PATTERN_ATTACH)
        self.assertEqual(
            plan["steps"][0]["payload"]["pattern"]["source"],
            "NVIDIA/NemoClaw")

    def test_unknown_pattern_refused(self):
        with self.assertRaises(patterns.UnknownPatternError):
            dispatch.classify({"description": "x", "pattern": "nope"})

    def test_unknown_kind_hint_refused(self):
        with self.assertRaises(dispatch.UnknownTaskKindError):
            dispatch.classify(
                {"description": "x", "kind_hint": "nvidia.broadcast"})

    def test_docked_refused(self):
        with self.assertRaises(ValueError):
            dispatch.classify({"description": "x"}, gear="DOCKED")

    def test_bad_task_refused(self):
        with self.assertRaises(ValueError):
            dispatch.classify({"description": "  "})
        with self.assertRaises(ValueError):
            dispatch.classify("not a dict")

    def test_skill_route_step_executes(self):
        plan = dispatch.classify(
            {"description": "write a CUDA kernel for a reduction"})
        result = dispatch.execute_step(plan["steps"][-1])
        self.assertEqual(result["kind"], dispatch.KIND_SKILL_ROUTE)
        self.assertTrue(result["candidates"])


class TestAuroraFusion(unittest.TestCase):
    """The real seam: the engine as one of Aurora's SPEs."""

    def test_register_submit_dispatch(self):
        cell_dna = os.path.expanduser("~/workspace/cell-dna")
        if cell_dna not in sys.path:
            sys.path.insert(0, cell_dna)
        import aurora_ppe

        with tempfile.TemporaryDirectory() as tmp:
            aurora = aurora_ppe.Aurora(
                os.path.join(tmp, "strand.jsonl"),
                journal_path=os.path.join(tmp, "aurora.jsonl"))
            spe = dispatch.register_with_aurora(aurora)
            self.assertEqual(spe.name, "NvidiaDevAIToolkit")
            for kind in dispatch.TASK_KINDS:
                self.assertEqual(aurora.routes[kind], "NvidiaDevAIToolkit")

            task_id, task_addr = aurora.submit(
                "nvidia.dev_plan",
                {"engine_kind": "nvidia.dev_plan",
                 "task": {"description":
                          "tune a CuTile kernel for performance"},
                 "gear": "CRUISE"})
            record = aurora.dispatch(task_id, task_addr)
            self.assertIsInstance(record, dict)
            history = json.dumps(aurora.ppe.task_history(task_id))
            self.assertIn("tilegym", history)

            with self.assertRaises(aurora_ppe.UnknownKindError):
                aurora.submit("nvidia.broadcast", {"x": 1})


if __name__ == "__main__":
    unittest.main()
