# Subscription Usage

New users: follow the [onboarding and troubleshooting guide](docs/USER_GUIDE.md).

For Noctalia users: [ai-usagebar backend setup](docs/AI_USAGEBAR.md).

One local Codex plugin for Codex, Claude, and Ollama Cloud subscription quotas.
Ask: **Show my weekly subscription usage.** The `get_subscription_usage` MCP tool
accepts `all`, `codex`, `claude`, or `ollama` and returns percentages used and
remaining, UTC reset times, observation times, and independent provider errors.

## Requirements and installation

Linux/WSL, Python 3.10+, `uv` on PATH, and your own provider credentials.
The first MCP launch downloads the pinned Python MCP SDK through uv; subsequent
launches reuse uv's dependency cache. No daemon, listening port, model execution,
or paid inference is needed. This plugin does not add a desktop toolbar widget.

From the enclosing marketplace repository:

```bash
codex plugin marketplace add /absolute/path/to/subscription-usage-plugin
codex plugin add subscription-usage@rford-subscriptions
```

Start a new Codex session for the installed tools and skill to load. Arch Linux uses the same entrypoint, but a fresh Arch installation has not
yet been independently validated. Install it there separately with that machine's
credentials. A local installation does not enable a cloud-hosted chat.

For direct usage without uv or MCP dependencies:

```bash
python3 plugins/subscription-usage/scripts/usage.py
python3 plugins/subscription-usage/scripts/usage.py --provider claude
```

## Credentials (direct backend)

Credentials are read at request time and never copied into the package or
returned by the tool. Environment variables must be present in the process
launching Codex. API keys for OpenAI/Anthropic API billing are not subscription
logins and are not used as substitutes.
The Codex compatibility overlay explicitly forwards only the credential and
path variables listed below; secret values are never written in manifests.

| Provider | Default | Optional override |
| --- | --- | --- |
| Codex | `$CODEX_HOME/auth.json`, otherwise `~/.codex/auth.json`; ChatGPT subscription login | `SUB_USAGE_CODEX_AUTH_FILE` |
| Claude | `$CLAUDE_CONFIG_DIR/.credentials.json`, otherwise `~/.claude/.credentials.json` | `CLAUDE_CODE_OAUTH_TOKEN` or `SUB_USAGE_CLAUDE_AUTH_FILE` |
| Ollama Cloud | `OLLAMA_API_KEY` | `SUB_USAGE_OLLAMA_KEY_FILE` pointing to a private text file containing only the key |

Sign in with each provider's CLI if its subscription credentials are missing or
expired. This plugin does not refresh tokens or modify shared credential files.
Keychain-only logins are not supported in this version. Do not paste keys into
chat or commit them; use your existing environment or a file with mode 0600.

## Meaning and limitations (direct backend)

- Percentages are quota utilization, not token counts or API spending.
- Codex weekly windows are recognized by `limit_window_seconds == 604800`,
  regardless of whether they are primary or secondary. Additional named model
  quotas are not included in this version.
- Claude uses the displayed `seven_day.utilization`; the provider's finer
  `utilization_precise` can differ. Sonnet/Opus windows are separately labeled
  when supplied. Generic future quota schemas are not guessed.
- Ollama legacy weekly/session remaining percentages are converted to used
  percentages. New credit plans return monthly utilization instead. A missing
  weekly quota remains null; monthly usage is never called weekly usage.
- Each successful/error result is cached for 60 seconds in the MCP process.
  HTTP 429 honors longer Retry-After values, capped at one day. Separate CLI
  invocations have separate caches; avoid polling more than once per minute.
- Requests have a 15-second timeout, do not follow redirects, and expose only
  normalized quota fields. HTTP response bodies and account identifiers are
  not returned. No usage snapshots are written to disk.
- Authentication failures and changed schemas return unavailable, never 0%.
  Codex and Claude subscription endpoints may change without notice.

## Sources and provenance

Implemented independently against the installed credentials and verified live
provider responses. No code from the user's Arch `ai-overview` plugin has been
copied: the initial version was implemented independently. Version 0.3 adds an optional
[ai-usagebar CLI adapter](docs/AI_USAGEBAR.md), also without copying upstream code.

- [Ollama balance API](https://docs.ollama.com/api/balance)
- [Codex quota endpoint reference](https://github.com/gubasso/codex-session/blob/develop/docs/wham-usage-api-spec.md)
- [Plugin package documentation](https://developers.openai.com/plugins/build/plugins)
- Runtime sources: `https://chatgpt.com/backend-api/wham/usage`,
  `https://api.anthropic.com/api/oauth/usage`, `https://ollama.com/api/balance`.

## Verification

Run the repository's `verify_live.py` using uv. It starts the actual MCP server,
checks tool discovery and annotations, reads all three real providers, validates
percentage complements/reset formats, checks cache reuse, and ensures invalid
provider input is rejected. It requires valid credentials for all providers;
no mock credentials or provider data are used.

## Version 0.2: subscription pace advice

Each provider now includes `advice`: a signal, explanation, elapsed days and projected weekly percentage where possible. Projection = used percentage × 7 / elapsed days, inferred from the next weekly reset. Projections may exceed 100%; they estimate demand, not an actual allowed quota.

- Consider higher: at least 95% already used, or >=90% projected after one day.
- Consider lower: <=30% projected after four days; suppressed if a session/five-hour quota is >=90%.
- Otherwise monitor, or insufficient data for missing resets/early windows.

These are heuristic review prompts, not automatic subscription decisions. No history is stored; confirm low usage across several representative weeks before downgrading. Bursty work, changed quotas, and nonstandard reset windows can invalidate linear projections. Monthly-only plans get no weekly advice. Tier availability, feature needs and prices must be checked separately.

## Enable or disable advice (v0.2.2)

Advice is on by default. Ask “show usage without subscription advice” to disable it for a call, or “include subscription advice” to enable it. The MCP argument is `include_advice: false` / `true`; omitted or null honors the environment default. Disabled responses omit advice entirely while preserving usage data. Switching does not refetch cached quotas.

For a persistent default, add `export SUB_USAGE_ADVICE=off` to the shell configuration used to launch Codex, then restart Codex. Use `on` to re-enable. Per-call overrides take precedence. Supported values: on/off, true/false, 1/0; invalid values return a configuration error.

```bash
python3 plugins/subscription-usage/scripts/usage.py --no-advice
python3 plugins/subscription-usage/scripts/usage.py --advice
```
