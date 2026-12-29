"""Tests for the skill_router `views` extension (staged, 29 Dec 2026).

Source of the change: GOOGLE-RE-INVOKE-TOOL-RETRIEVAL-2026.md
(Re-Invoke, EMNLP 2024) — enrich the tool side with multiple
retrieval views instead of ranking on the description alone.

Run against the staged skill_router.py by placing this file beside
it, or at landing from the toolkit tree with the module updated.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skill_router


def _entry(name, description, views=None):
    return {"name": name, "folder": name, "description": description,
            "families": [], "views": views or [],
            "path": "/nonexistent/" + name}


class TestViewsParsing(unittest.TestCase):
    def test_comma_separated_views(self):
        fm = skill_router.parse_frontmatter(
            "---\nname: demo\ndescription: Does a thing.\n"
            "views: check a pull request, review my diff\n---\nbody")
        self.assertEqual(fm["views"],
                         ["check a pull request", "review my diff"])

    def test_dash_list_views(self):
        fm = skill_router.parse_frontmatter(
            "---\nname: demo\ndescription: Does a thing.\n"
            "views:\n  - check a pull request\n  - review my diff\n"
            "---\nbody")
        self.assertEqual(fm["views"],
                         ["check a pull request", "review my diff"])

    def test_no_views_is_empty(self):
        fm = skill_router.parse_frontmatter(
            "---\nname: demo\ndescription: Does a thing.\n---\nbody")
        self.assertEqual(fm["views"], [])

    def test_existing_fields_unchanged(self):
        fm = skill_router.parse_frontmatter(
            "---\nname: demo\ndescription: Does a thing.\n"
            "tags: alpha, beta\n---\nbody")
        self.assertEqual(fm["name"], "demo")
        self.assertEqual(fm["description"], "Does a thing.")
        self.assertEqual(fm["tags"], ["alpha", "beta"])


class TestViewsScoring(unittest.TestCase):
    def test_view_hit_outranks_description_only_hit(self):
        entries = [
            _entry("plain-skill", "handles pull requests and diffs"),
            _entry("viewed-skill", "something else entirely",
                   views=["check a pull request"]),
        ]
        hits = skill_router.query(entries, "check a pull request")
        self.assertEqual(hits[0]["name"], "viewed-skill")

    def test_no_views_behaves_as_before(self):
        entries = [
            _entry("alpha", "quantum widgets and gadgets"),
            _entry("beta", "classical widgets"),
        ]
        hits = skill_router.query(entries, "quantum widgets")
        self.assertEqual(hits[0]["name"], "alpha")
        self.assertEqual(hits[0]["score"], 2)  # two description-token hits

    def test_legacy_entry_without_views_key(self):
        legacy = {"name": "old", "folder": "old",
                  "description": "legacy description tokens",
                  "families": [], "path": "/nonexistent/old"}
        hits = skill_router.query([legacy], "legacy tokens")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["name"], "old")


class TestViewsIndexRoundTrip(unittest.TestCase):
    def test_build_index_carries_views(self):
        with tempfile.TemporaryDirectory() as lib:
            folder = os.path.join(lib, "demo-skill")
            os.makedirs(folder)
            with open(os.path.join(folder, "SKILL.md"), "w",
                      encoding="utf-8") as fh:
                fh.write("---\nname: demo-skill\n"
                         "description: Demonstrates views.\n"
                         "views: show me a demo, run the demo\n"
                         "---\n# Demo\n")
            entries = skill_router.build_index(lib)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["views"],
                         ["show me a demo", "run the demo"])


if __name__ == "__main__":
    unittest.main()
