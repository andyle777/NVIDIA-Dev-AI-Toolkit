"""Command line for the NVIDIA Dev AI Toolkit.

  python3 -m nvidia_dev_ai_toolkit.cli build-index
  python3 -m nvidia_dev_ai_toolkit.cli route "tune a CuTile kernel" [--limit N]
  python3 -m nvidia_dev_ai_toolkit.cli plan '<task JSON>' [--gear BOOST]
  python3 -m nvidia_dev_ai_toolkit.cli patterns
"""

import json
import os
import sys

from . import dispatch, patterns, skill_router


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]

    if cmd == "build-index":
        entries = skill_router.build_index()
        out = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), skill_router.INDEX_FILENAME)
        skill_router.save_index(entries, out)
        print(f"indexed {len(entries)} skills -> {out}")
        return 0

    if cmd == "route":
        limit = 5
        if "--limit" in rest:
            i = rest.index("--limit")
            limit = int(rest[i + 1])
            rest = rest[:i] + rest[i + 2:]
        task = " ".join(rest)
        index_path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), skill_router.INDEX_FILENAME)
        entries = (skill_router.load_index(index_path)
                   if os.path.isfile(index_path)
                   else skill_router.build_index())
        for hit in skill_router.query(entries, task, limit=limit):
            print(f"{hit['score']:>3}  {hit['name']:<45} "
                  f"{','.join(hit['families'])}")
        return 0

    if cmd == "plan":
        gear = "CRUISE"
        if "--gear" in rest:
            i = rest.index("--gear")
            gear = rest[i + 1]
            rest = rest[:i] + rest[i + 2:]
        task = json.loads(rest[0])
        print(json.dumps(dispatch.classify(task, gear=gear), indent=1))
        return 0

    if cmd == "patterns":
        for name, rec in sorted(patterns.PATTERN_INDEX.items()):
            print(f"{name}\n  {rec['title']}\n  source: {rec['source']}"
                  f"\n  when: {rec['when']}")
        return 0

    print(f"unknown command {cmd!r}\n{__doc__}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
