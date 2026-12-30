# NVIDIA Dev AI Toolkit

**Repository baseline:** `3a761e27` records the initial standalone release. Current head is `7ce3bb9a`, with the full suite at 29/29 plus the router views tests at 8/8. The skill index describes a 645-entry local library snapshot, not a guarantee the installed library is identical on another machine. The gateway remains explicitly gated.

Samus's harness-layer dev toolkit. Built 26 Dec 2026 as the
**NVIDIA Dev Engine** at Andy's order ("Make The NVIDIA Dev Engine
and combine it with the PPE of your choice" — "Fusion time"), and
renamed the **NVIDIA Dev AI Toolkit** on 27 Dec 2026, again at
Andy's order, for its own repo. **Edition by Andy + Samus.**

It fuses the night's NVIDIA haul into one routed system:

1. **Skill router** (`nvidia_dev_ai_toolkit/skill_router.py`) — a
   real index over the local skill library in
   `~/workspace/custom-skills/` (645 skills in the current local
   library snapshot). Each entry carries the skill's name, one-line purpose
   (from its SKILL.md frontmatter), and family tags. `query()`
   returns ranked candidates for a task description — deterministic
   weighted token scoring, no model call. The router also supports
   per-skill `views:` routing (landed 29 Dec 2026). Follows the
   catalogue-router pattern of the library's own
   `nvidia-skill-finder` skill.
2. **Gateway route** (`nvidia_dev_ai_toolkit/gateway.py`) — bulk
   triage/draft grunt work via Cloudflare Workers AI through the
   registered connector helper, with the combined
   `nvidia-cloudflare-gateway` skill's guardrails enforced in code:
   private context is refused before any call (flag or markers),
   the credential never enters this process (the helper owns it;
   calls are argv lists, never shell strings), prompt size is
   capped, and output returns flagged `trusted: False` — it is
   checked before use, always.
3. **Blueprint pattern library** (`patterns.md` +
   `nvidia_dev_ai_toolkit/patterns.py`) — six named, citable
   patterns from the 26 Dec blueprint haul (NemoClaw plan/apply,
   MAIW governed lifecycle, trace→eval loop, data flywheel,
   deterministic retrieval, propose-validate-revert), each with
   source repo and when-to-use. A test keeps the machine index and
   the document in sync. Upstream sources stay credited in
   `patterns.md` — the rename changes the toolkit's name, not the
   patterns' provenance.
4. **Aurora dispatch interface**
   (`nvidia_dev_ai_toolkit/dispatch.py`) — the fusion seam, below.

## The Aurora fusion

The PPE chosen is **Aurora**, the dispatcher PPE of Andy's Cell-DNA
architecture (MOTHER = memory, Aurora = dispatch). The fusion is
done from the toolkit side, against Aurora's *actual* contract as
read from `~/workspace/cell-dna/aurora_ppe.py` and
`dispatcher.py` — Cell-DNA's core is not patched, and nothing in
this repo writes there:

- The toolkit presents as a Cell-DNA SPE:
  `SPE("NvidiaDevAIToolkit", {four task kinds}, handler)` with a
  module-level handler taking a JSON-serialisable dict payload —
  exactly the shape `dispatcher.SPE` requires.
- `register_with_aurora(aurora)` calls `aurora.register(spe)`;
  Aurora routes the toolkit's kinds to it and journals the routes
  on her own strand. Dispatch stays hers; the toolkit is one of
  her specialists.
- Task kinds: `nvidia.skill_route`, `nvidia.gateway_bulk`,
  `nvidia.pattern_attach`, `nvidia.dev_plan`.
- The toolkit's own planner mirrors Aurora's intake law: validate
  first, refuse loudly (unknown kinds raise
  `UnknownTaskKindError`, the mirror of Aurora's
  `UnknownKindError`), never broadcast, plans are
  JSON-serialisable dicts.
- `classify(task, gear)` returns the dispatch plan: receive task →
  classify (skill route / gateway bulk / pattern attach /
  decisive-local) → ordered steps with rationale. Gearbox-aware:
  **CRUISE** = local skills only, no gateway spend (bulk work
  batches locally); **BOOST** = gateway bulk allowed; **DOCKED** =
  refused loudly (background jobs only). Private bulk work never
  crosses the gateway route in any gear.

Verified live: the test suite registers the toolkit with a real
Aurora instance (state in a temp dir), submits an
`nvidia.dev_plan` task, dispatches it, and finds the router's
tilegym candidates in the task history; Aurora refuses an unknown
kind with her own `UnknownKindError`.

## Use

```bash
cd ~/workspace/nvidia-dev-ai-toolkit
python3 -m nvidia_dev_ai_toolkit.cli build-index
python3 -m nvidia_dev_ai_toolkit.cli route "tune a CuTile kernel for performance"
python3 -m nvidia_dev_ai_toolkit.cli plan '{"description":"triage 400 scan findings","bulk":true}' --gear BOOST
python3 -m nvidia_dev_ai_toolkit.cli patterns
python3 -m unittest discover -s tests -v
```

## Proven vs unproven

**Proven (26 Dec 2026, original build; re-verified under the new
name 27 Dec 2026):**

- Skill index builds over the real library: 645 skills; router
  returns sane ranked candidates on live queries.
- Direct Workers AI `ai-run` route through the wrapper: live call
  returned `status: ok`, 263 tokens, 8.955 neurons. The model
  rambled past its one-word instruction — the documented
  bare-prompt behaviour, and the reason gateway output is treated
  as untrusted.
- Aurora fusion: real registration, routing, submit, dispatch, and
  refusal, per the test suite (29/29 on full
  `tests/` discovery — proof run 29 Dec 2026 — plus the router
  views tests at 8/8; `test_engine.py`
  alone is 24 — see `BUILD-REPORT.md` for the original build
  record).

**Unproven / standing limits:**

- Routing *through* the AI Gateways (`samus-gateway`,
  `cloudflaregateway`) is UNPROVEN — `gateway.ai.cloudflare.com`
  is not a registered connector host. The client treats gateway
  routing as optional and falls back to direct `ai-run`, flagged
  in results.
- The 645 skills are installed, not mastered: every one is SEALED
  under the Pause-Gated Ledger until a proof event moves it.
- The toolkit is routing/orchestration only (stdlib Python). It
  runs no inference and drives no GPU; the blueprints it cites
  mostly describe GPU systems this VM does not have.
- The SPE handler executes local steps at plan time; the gateway
  step is planned, not executed, unless a caller explicitly passes
  `execute_gateway=True` — spending stays gated by design.

## Provenance

- Patterns carry their upstream NVIDIA blueprint sources in
  `patterns.md`; the skill index describes the NVIDIA/skills
  library and the rest of the local loadout. Nothing upstream is
  re-licensed or re-credited by the rename.
- This repo is the toolkit itself. The Dev Engine's first driving
  job — the Skill Optimizer trace→eval upgrade of 26 Dec 2026 —
  lives in the skill-optimizer repo, as it did before the rename.
