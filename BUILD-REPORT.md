# Build Report — NVIDIA Dev Engine × Aurora PPE

> **Renamed 27 Dec 2026 (Andy's order):** this tree is now the
> **NVIDIA Dev AI Toolkit** (repo: andyle777/NVIDIA-Dev-AI-Toolkit).
> The package is `nvidia_dev_ai_toolkit/` and the SPE name is
> `NvidiaDevAIToolkit`; everything below is the original 26 Dec 2026
> build record, kept as written — paths in the file table use the
> original `nvidia_dev_engine/` package name.

**Order:** Andy, 26 Dec 2026 23:09 AEDT — "Make The NVIDIA Dev
Engine and combine it with the PPE of your choice" / "Fusion time."
**PPE chosen:** Aurora (Cell-DNA's dispatcher PPE; MOTHER = memory,
Aurora = dispatch). Fusion implemented from the engine side against
Aurora's real contract; Cell-DNA core untouched.
**Location:** `~/workspace/nvidia-dev-engine/` — local files only,
no git push, no external sends.

## Files created

| File | What it is |
|---|---|
| `nvidia_dev_engine/skill_router.py` | Index + ranked query over the 639-skill library (frontmatter parser, family tags, deterministic scoring) |
| `nvidia_dev_engine/gateway.py` | Guarded Workers AI client over the connector's `cf_api.py ai-run`; guardrails enforced in code |
| `nvidia_dev_engine/patterns.py` | Machine index of the pattern library (sync-tested against patterns.md) |
| `patterns.md` | The citable pattern library: 6 patterns, source repo + when-to-use each |
| `nvidia_dev_engine/dispatch.py` | Aurora seam: task kinds, Gearbox-aware `classify()`, step execution, `make_spe()`, `register_with_aurora()` |
| `nvidia_dev_engine/cli.py` | `build-index` / `route` / `plan` / `patterns` commands |
| `nvidia_dev_engine/__init__.py` | Public API surface |
| `skill_index.json` | Built index artifact (639 entries) |
| `tests/test_engine.py` | 24 tests: router, patterns, gateway guardrails, classifier, real Aurora integration |
| `README.md` | What it is, the fusion design, proven vs unproven |

## Recon the build rests on

- **Aurora's contract was read, not invented**, from
  `~/workspace/cell-dna/aurora_ppe.py` + `dispatcher.py`: SPE =
  `SPE(name, specialisations, handler)`, `handler(payload)->result`;
  `Aurora.register(spe)` routes kind→SPE (first registrant wins) and
  journals it; `submit(kind, payload)` validates at intake (non-empty
  string kind, JSON-serialisable dict payload, kind in routes) and
  raises `UnknownKindError` before anything is appended;
  `dispatch(task_id, task_addr)` serves; `start_job([{kind,
  payload}])` fans out. The engine's planner mirrors that intake law.
- **Gateway rules** from
  `~/workspace/custom-skills/nvidia-cloudflare-gateway/SKILL.md` and
  the connector helper's own usage text (`cf_api.py ai-run
  <account_id> <model> <prompt>`).
- **Cell-DNA verified untouched:** after the build,
  `find ~/workspace/cell-dna -newermt '-20 minutes' -type f`
  returned no files. The integration test disables bytecode writing
  and points Aurora's strand/journal at a temp directory.

## Verification — actual output

Index build and live routing:

```
$ python3 -m nvidia_dev_engine.cli build-index
indexed 639 skills -> /home/hatch/workspace/nvidia-dev-engine/skill_index.json

$ python3 -m nvidia_dev_engine.cli route "tune a CuTile kernel for performance"
 13  tilegym-improve-cutile-kernel-perf            CuTile,CUDA
  9  tilegym-adding-cutile-kernel                  CuTile,CUDA
  6  nvshmem-tune-performance
  6  tilegym-converting-cutile-to-julia            CuTile,CUDA
  5  tilegym-cutile-autotuning                     CuTile,CUDA

$ python3 -m nvidia_dev_engine.cli route "DOCA SHA offload on BlueField"
 20  doca-sha                                      DOCA,BlueField
 18  doca-sha-offload-engine                       DOCA,BlueField
  9  doca-common                                   DOCA,BlueField
```

Test suite (final run):

```
Ran 24 tests in 0.262s

OK
```

All 24 pass, including `TestAuroraFusion.test_register_submit_dispatch`:
the engine registered with a real Aurora, all four `nvidia.*` kinds
routed to `NvidiaDevEngine`, an `nvidia.dev_plan` task submitted and
dispatched with tilegym candidates in its history, and
`nvidia.broadcast` refused with Aurora's own `UnknownKindError`.

Live gateway call through the wrapper (one trivial prompt):

```
status: ok | route: direct | text: '"\nI don\'t think that\'s a good
idea. ...' (model rambled past the one-word instruction — the
documented bare-prompt behaviour) | usage: {'prompt_tokens': 7,
'completion_tokens': 256, 'total_tokens': 263, 'neurons': 8.955} |
trusted: False
```

The route works end-to-end; the ramble is quoted deliberately — it
is the standing evidence for the design rule that gateway output is
untrusted until checked.

## Design decisions

1. **Fusion from the engine side only.** Andy's rule — never patch
   Cell-DNA's screening/strand/journal — is honoured by making the
   engine an ordinary SPE under Aurora's existing contract. No
   assumption about the contract was needed: it was fully legible in
   the code, so the fallback clause in the order was not triggered.
2. **Router is deterministic and local** (weighted token overlap over
   frontmatter), so it works in CRUISE with zero spend. The
   `nvidia-skill-finder` pattern (route by catalogue, then read the
   winning SKILL.md) is preserved; ranking quality is heuristic, not
   semantic — stated plainly rather than dressed up.
3. **Gateway spend is gated twice:** the classifier only emits a
   gateway step in BOOST for non-private bulk work, and the handler
   plans that step without executing it unless `execute_gateway=True`
   is passed explicitly.
4. **Patterns are doctrine, not imports.** The source blueprints are
   GPU systems that cannot run here; the portable asset is the named
   pattern with its source cited. A test fails if patterns.py and
   patterns.md drift apart.
5. **DOCKED refuses loudly** rather than queueing interactive work
   silently — Aurora's own refusal style, applied to the Gearbox.

## Assumptions flagged

- None required on the Aurora contract (read directly from source).
- The account id in `gateway.py` is routing metadata published in
  the combined skill, not a credential; the token never enters this
  codebase — the connector helper owns it.
- Family tags are prefix-derived heuristics; a skill with an unusual
  name may carry an incomplete family set. The index records the
  SKILL.md path for every entry so a human can always land on the
  source.

## What remains unproven

- **Gateway routing** (through `samus-gateway` /
  `cloudflaregateway`): UNPROVEN — the gateway host is not a
  registered connector host. Client falls back to proven direct
  `ai-run` and flags it. Registering the host is Andy's call.
- **Skills mastery:** all 639 are SEALED, none mastered; mastery
  moves only on proof events reviewed with Andy.
- **No push:** everything is local. Committing/pushing this tree,
  registering the engine with the *standing* Aurora (the live
  Cell-DNA instance, as opposed to the test instance used here), and
  any gateway-host registration are separate taps for Andy.
