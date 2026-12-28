"""Gateway route for the NVIDIA Dev AI Toolkit.

Bulk triage/draft grunt work via Cloudflare Workers AI, through the
registered connector helper (custom.cloudflare-token/bin/cf_api.py).
The guardrails from the nvidia-cloudflare-gateway combined skill are
enforced here, in code, not just documented:

  1. Decisive work never comes through here — this client is for
     cheap, checkable text grunt work only; its output is untrusted
     until Samus checks it.
  2. NO private context through the route: a prompt flagged private,
     or carrying private-context markers, is refused before any call.
  3. The credential never appears in this process: the helper owns
     it. This module never reads, accepts, or logs a key; the call is
     an argv list (no shell), so the prompt cannot smuggle flags.
  4. The direct `ai-run` route is PROVEN (HTTP 200, 26 Dec 2026).
     Routing through the AI Gateways (samus-gateway /
     cloudflaregateway) is UNPROVEN — gateway.ai.cloudflare.com is
     not a registered connector host. route="gateway" therefore
     falls back to direct ai-run and says so in the result.
"""

import json
import os
import subprocess

CF_API = os.path.expanduser(
    "~/workspace/custom-connectors/custom.cloudflare-token/bin/cf_api.py")

# Account id is routing metadata published in the combined skill,
# not a credential. The token itself lives only in the connector.
ACCOUNT_ID = "5890c992efa520e82fe9ecf0e1018c3a"

# Chat-shaped default: the helper sends a bare prompt, and raw
# completion models ramble (combined skill, 26 Dec 2026).
DEFAULT_MODEL = "@cf/meta/llama-3.1-8b-instruct"

MAX_PROMPT_CHARS = 24000

# Markers that mean "this looks like private context" — memory files,
# standing-context files, credential material. Refused by default;
# only Andy can name an exception, and he does it per run, in person,
# not through this module.
PRIVATE_MARKERS = (
    "MEMORY.md", "SOUL.md", "USER.md", "IDENTITY.md",
    "memory/people/", "BEGIN USER CONTEXT",
    "api_key", "api key", "password", "passwd", "secret key",
    "private key", "credential", "-----BEGIN",
)


class PrivateContextError(ValueError):
    """Refusal: private context may not cross the gateway route."""


class GatewayError(RuntimeError):
    """The connector helper failed or returned unusable output."""


def assert_no_private_context(prompt, private=False):
    if private:
        raise PrivateContextError(
            "prompt is flagged private: private context does not go "
            "through the gateway route (combined-skill rule 3)")
    low = prompt.lower()
    for marker in PRIVATE_MARKERS:
        if marker.lower() in low:
            raise PrivateContextError(
                f"prompt carries private-context marker {marker!r}: "
                "refused before any gateway call")
    return True


class GatewayClient:
    """Workers AI bulk-grunt client with the guardrails built in.

    dry_run=True (the default) never executes
    the helper: it returns the exact call it WOULD make, so a plan can
    be inspected and quoted without spending neurons. Callers must
    explicitly choose dry_run=False to execute the connector helper.
    """

    def __init__(self, account_id=ACCOUNT_ID, model=DEFAULT_MODEL,
                 dry_run=True, timeout_s=120):
        if not model.startswith("@cf/"):
            raise ValueError(
                f"model must be a Workers AI id ('@cf/...'), got {model!r}")
        self.account_id = account_id
        self.model = model
        self.dry_run = dry_run
        self.timeout_s = timeout_s

    def _argv(self, prompt):
        return ["python3", CF_API, "ai-run", self.account_id,
                self.model, prompt]

    def run_bulk(self, prompt, route="direct", private=False):
        """Run one bulk grunt prompt. Returns a result dict.

        route="gateway" is accepted for planning but falls back to
        the proven direct route, flagged in the result — the routed
        path is unproven (see module docstring).
        """
        assert_no_private_context(prompt, private=private)
        if len(prompt) > MAX_PROMPT_CHARS:
            raise GatewayError(
                f"prompt is {len(prompt)} chars; bulk route cap is "
                f"{MAX_PROMPT_CHARS} — split the batch instead")
        route_note = None
        effective_route = route
        if route == "gateway":
            effective_route = "direct"
            route_note = ("gateway routing UNPROVEN (gateway host not "
                          "a registered connector host); fell back to "
                          "proven direct ai-run")
        elif route != "direct":
            raise ValueError(f"unknown route {route!r}")
        argv = self._argv(prompt)
        if self.dry_run:
            return {"status": "dry_run", "route": effective_route,
                    "route_note": route_note, "model": self.model,
                    "argv": argv, "text": None, "usage": None,
                    "trusted": False}
        proc = subprocess.run(argv, capture_output=True, text=True,
                              timeout=self.timeout_s)
        if proc.returncode != 0:
            raise GatewayError(
                f"cf_api ai-run failed (exit {proc.returncode}): "
                f"{proc.stderr.strip()[:400]}")
        try:
            payload = json.loads(proc.stdout)
            text = payload["result"]["response"]
            usage = payload["result"].get("usage")
        except (ValueError, KeyError, TypeError) as exc:
            raise GatewayError(
                f"unusable ai-run output: {exc}; stdout[:200]="
                f"{proc.stdout[:200]!r}") from exc
        return {"status": "ok", "route": effective_route,
                "route_note": route_note, "model": self.model,
                "argv": argv, "text": text, "usage": usage,
                # Gateway output is untrusted until Samus checks it.
                "trusted": False}
