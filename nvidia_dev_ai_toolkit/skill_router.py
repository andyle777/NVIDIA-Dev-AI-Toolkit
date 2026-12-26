"""Skill router for the NVIDIA Dev AI Toolkit.

Indexes the local NVIDIA skill library (~/workspace/custom-skills/) and
answers "which skill(s) fit this task?" with a ranked candidate list.

Pattern followed: nvidia-skill-finder (the catalogue router in the
library itself) — route by catalogue metadata first, read the winning
SKILL.md before working. This router is the deterministic, local half
of that pattern: it reads each SKILL.md's frontmatter (name,
description, metadata tags) and ranks by weighted token overlap.
Stdlib only; no model call; safe to run in CRUISE gear.
"""

import json
import os
import re

DEFAULT_LIBRARY = os.path.expanduser("~/workspace/custom-skills")
INDEX_FILENAME = "skill_index.json"

_STOPWORDS = frozenset(
    "a an and are as at be by for from how i in into is it of on or "
    "the to use used using when with work works my me do does".split()
)

# Family tags derived from skill-name prefixes. A skill can carry more
# than one family (e.g. bionemo-* is both BioNeMo and NeMo).
_FAMILY_PREFIXES = (
    ("bionemo-", ("BioNeMo", "NeMo")),
    ("nemo-", ("NeMo",)),
    ("nemotron-", ("Nemotron",)),
    ("doca-", ("DOCA", "BlueField")),
    ("tao-", ("TAO",)),
    ("tilegym-", ("CuTile", "CUDA")),
    ("cuda", ("CUDA",)),
    ("cccl", ("CUDA", "CCCL")),
    ("jetson-", ("Jetson", "Edge")),
    ("runai-", ("Run:ai", "Fleet")),
    ("earth2studio-", ("Earth2Studio",)),
    ("holoscan-", ("Holoscan",)),
    ("hsb-", ("Holoscan",)),
    ("dicom-", ("Medical Imaging",)),
    ("nv-generate-", ("Medical Imaging",)),
    ("nv-segment-", ("Medical Imaging",)),
    ("nv-reason-", ("Medical Imaging",)),
    ("digital-health-", ("Medical Imaging", "Clinical ASR")),
    ("physical-ai-", ("Physical AI",)),
    ("cdf-", ("Cosmos Data Factory",)),
    ("amc-", ("AutoMagicCalib",)),
    ("ai4m-", ("AI for Media",)),
    ("aisim-", ("AISim",)),
    ("compileiq-", ("CompileIQ",)),
    ("codonfm-", ("BioNeMo", "CodonFM")),
    ("boltz2-", ("BioNeMo",)),
    ("warp-", ("Warp", "CUDA")),
    ("dynamo-", ("Dynamo",)),
    ("nixl-", ("NIXL",)),
    ("nvat-", ("Attestation",)),
    ("cuopt", ("cuOpt", "Optimisation")),
    ("portfolio-", ("Finance", "cuOpt")),
    ("rag-", ("RAG",)),
    ("data-designer", ("Data Designer",)),
)


def _tokens(text):
    return [t for t in re.findall(r"[a-z0-9][a-z0-9.+#-]*", text.lower())
            if t not in _STOPWORDS and len(t) > 1]


def families_for(name, tags=()):
    fams = []
    for prefix, fam in _FAMILY_PREFIXES:
        if name.startswith(prefix):
            for f in fam:
                if f not in fams:
                    fams.append(f)
    for t in tags:
        if t and t not in fams:
            fams.append(t)
    return fams


def _unfold(value_lines):
    return " ".join(line.strip() for line in value_lines).strip()


def parse_frontmatter(text):
    """Extract {name, description, tags} from a SKILL.md's YAML frontmatter.

    Deliberately a small parser, not a YAML engine: handles plain,
    quoted, and folded (>- / >) scalars for the two fields the router
    needs, plus the metadata tags line when present.
    """
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    lines = text[3:end].splitlines()
    out = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(name|description|tags):\s*(.*)$", line)
        if m:
            key, rest = m.group(1), m.group(2).strip()
            if rest in (">-", ">", "|-", "|"):
                block = []
                i += 1
                while i < len(lines) and (lines[i].startswith((" ", "\t"))
                                          or not lines[i].strip()):
                    block.append(lines[i])
                    i += 1
                out[key] = _unfold(block)
                continue
            out[key] = rest.strip("\"'")
        i += 1
    tags = []
    raw_tags = out.pop("tags", "")
    if raw_tags:
        tags = [t.strip().strip("\"'") for t in raw_tags.split(",") if t.strip()]
    return {"name": out.get("name", ""),
            "description": out.get("description", ""),
            "tags": tags}


def build_index(library_dir=DEFAULT_LIBRARY):
    """Scan the library and return a list of skill entries (dicts)."""
    entries = []
    for folder in sorted(os.listdir(library_dir)):
        skill_md = os.path.join(library_dir, folder, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        with open(skill_md, encoding="utf-8", errors="replace") as fh:
            head = fh.read(8192)
        fm = parse_frontmatter(head)
        name = fm.get("name") or folder
        description = fm.get("description", "")
        if not description:
            # Fallback: first prose line after the frontmatter/title.
            for line in head.splitlines():
                line = line.strip()
                if line and not line.startswith(("#", "---", "name:",
                                                  "license:", "metadata:")):
                    description = line
                    break
        entries.append({
            "name": name,
            "folder": folder,
            "description": description,
            "families": families_for(name, fm.get("tags", ())),
            "path": skill_md,
        })
    return entries


def save_index(entries, index_path):
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump({"skills": entries}, fh, indent=1)
    return index_path


def load_index(index_path):
    with open(index_path, encoding="utf-8") as fh:
        return json.load(fh)["skills"]


def query(entries, task, limit=5):
    """Rank skills for a task description.

    Scoring: name-token hits weigh 3x, description-token hits 1x, and a
    whole-phrase hit on the skill name is decisive. Deterministic —
    ties break on skill name so results are stable across runs.
    """
    if not task or not task.strip():
        return []
    qtokens = _tokens(task)
    if not qtokens:
        return []
    qset = set(qtokens)
    scored = []
    for e in entries:
        name_tokens = set(_tokens(e["name"].replace("-", " ")))
        desc_tokens = _tokens(e["description"])
        desc_set = set(desc_tokens)
        score = 3 * len(qset & name_tokens) + len(qset & desc_set)
        # Frequency nudge: a token the description leans on repeatedly
        # is a stronger signal than a passing mention.
        score += sum(1 for t in desc_tokens if t in qset) // 4
        if e["name"].replace("-", " ") in task.lower():
            score += 10
        if score:
            scored.append((score, e["name"], e))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [{"name": e["name"], "score": s, "families": e["families"],
             "description": e["description"], "path": e["path"]}
            for s, _n, e in scored[:limit]]
