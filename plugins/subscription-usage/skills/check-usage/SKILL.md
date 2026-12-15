---
name: check-usage
description: Check weekly subscription usage percentages and reset times for Codex, Claude, and Ollama Cloud, individually or together.
---

Call `get_subscription_usage` with `provider` set to `all`, `codex`, `claude`, or
`ollama` as requested. If the MCP tool is not available, run the bundled script
`python3 ../../scripts/usage.py` relative to this SKILL.md directory (resolve its
absolute installed path first). Use `--provider` for an individual provider.

Show a short table: provider, weekly used %, weekly remaining %, reset time.
Convert UTC reset times to the user's known timezone and label it. Include the
observation time. Missing percentages are unavailable, never zero. Keep monthly,
session, and model-specific quotas separate from the overall weekly limit.
Ollama credit plans may only return monthly usage; explicitly label that period.

Report per-provider authentication or network errors without obscuring successful
providers. Never print credential files, bearer tokens, cookies, or raw HTTP
responses. Do not run inference to obtain quotas, renew credentials, or change
subscriptions. Refer to the bundled README for credential configuration.

Include each provider's advice.signal and explain its projected weekly usage when available. These are configurable-in-code heuristics, not provider rules: high pace is >=90% projected after at least one day, low pace is <=30% projected after at least four days, and >=95% already used flags immediate quota pressure. Early readings are inconclusive. A low weekly signal is suppressed when session usage is >=90%. Explain that projections assume steady usage and no historical trend has been established. Do not infer that a lower/higher tier exists or suits the user. Before naming a tier or quoting savings, verify current provider pricing, quota differences, and required features. Never change a subscription.

Respect the user's advice preference: pass `include_advice: false` for usage only or advice disabled, `true` when explicitly enabled, otherwise omit it to honor SUB_USAGE_ADVICE. When advice_enabled is false, do not generate your own tier advice. CLI equivalents are --no-advice and --advice. Per-call overrides do not persist; explain that SUB_USAGE_ADVICE=off in the environment launching Codex sets the default across sessions.

For Noctalia/ai-usagebar readings use `backend: "ai-usagebar"` (CLI `--backend ai-usagebar`). Otherwise omit backend to honor SUB_USAGE_BACKEND; direct remains the default. Identify the data source. Never silently fall back to direct when ai-usagebar fails, as accounts can differ. Stale/error readings are historical and must not be presented as current or used for advice. See ../../docs/AI_USAGEBAR.md for configuration and exact named-account selection. The CLI uses its own configuration, credential refresh and cache policies.
