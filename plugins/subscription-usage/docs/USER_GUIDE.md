# Onboarding and troubleshooting

[Plugin reference](../README.md) · [Report a problem](https://github.com/swdatasci/subscription-usage-plugin/issues)

## What you get

Subscription Usage adds a Codex chat tool that reads your Codex, Claude, and
Ollama Cloud subscription quotas. It reports percentages used and remaining,
reset times, and optional usage-pace advice. It does not change plans, execute
models, or add a niri toolbar widget. You can configure just the providers you
use; an unavailable provider does not prevent the others from reporting.

This is a local plugin. Credentials must exist in the environment running its
MCP process. A WSL installation does not install the plugin on Arch, Windows,
or a cloud-hosted Codex session.

Already using Noctalia AI Usage? Follow the [ai-usagebar backend guide](AI_USAGEBAR.md)
to reuse its CLI accounts and caches. The credential steps below describe the
default direct backend.

## 1. Check prerequisites

Use a Linux or WSL terminal with internet access and these commands available:

```bash
codex --version
codex plugin --help
python3 --version
uv --version
```

Python must be 3.10 or newer. If a command is missing, install it using its
maintainer's instructions: [Codex](https://developers.openai.com/codex/cli/),
[Python](https://www.python.org/downloads/), or [uv](https://docs.astral.sh/uv/getting-started/installation/).
If `codex plugin` is unavailable, update Codex before continuing.
The first MCP launch downloads its pinned SDK dependencies through uv.

Live verification has been performed in WSL. Arch uses the same Linux entrypoint,
but a fresh Arch installation has not yet been independently validated. Native
Windows/macOS and keychain-only credential storage are not validated targets.

## 2. Connect your providers

Use your own accounts. Never put tokens in a GitHub issue, chat message, plugin
manifest, or committed file.

### Codex

Sign in to Codex with your ChatGPT subscription using `codex login`. The plugin
reads `$CODEX_HOME/auth.json`, or `~/.codex/auth.json` when CODEX_HOME is unset.
An OpenAI API key alone does not provide the subscription quota used here.

If your existing credential file is elsewhere, export its path before launching
Codex:

```bash
export SUB_USAGE_CODEX_AUTH_FILE="/absolute/path/to/auth.json"
```

### Claude

Sign in through Claude Code's normal subscription login flow. The plugin reads
`$CLAUDE_CONFIG_DIR/.credentials.json`, defaulting to
`~/.claude/.credentials.json`. Alternatively, it accepts an existing
`CLAUDE_CODE_OAUTH_TOKEN` environment variable or a credential-file override:

```bash
export SUB_USAGE_CLAUDE_AUTH_FILE="/absolute/path/to/.credentials.json"
```

An Anthropic API billing key is not a substitute for a Claude subscription login.
The plugin does not refresh tokens; use the provider's login flow when needed.

### Ollama Cloud

If you already export `OLLAMA_API_KEY`, launch Codex from that environment.
Alternatively, keep your key in a private text file outside this repository,
containing only the key, and set:

```bash
chmod 600 /absolute/path/to/ollama-key
export SUB_USAGE_OLLAMA_KEY_FILE="/absolute/path/to/ollama-key"
```

Use the actual path to your file. The environment API key takes precedence over
the file when both are set. This plugin reads the cloud account's balance;
it does not need a local Ollama model server.

Environment exports affect processes started from that shell. For persistence,
add path/settings exports to the appropriate shell startup file, then launch
Codex from a new terminal. Desktop launchers may not read that file; use their
environment configuration or launch Codex from the configured terminal.

## 3. Install

```bash
codex plugin marketplace add swdatasci/subscription-usage-plugin
codex plugin add subscription-usage@rford-subscriptions
codex plugin list --marketplace rford-subscriptions --json
```

The listing should show the plugin as installed and enabled. Start a **new
Codex session**, then ask:

> Show my weekly subscription usage for Codex, Claude, and Ollama Cloud.

For a single account:

> Show only my Claude subscription usage.

A successful response includes usage percentages and, when supplied by the
provider, a reset time. Check the observation timestamp: an MCP result can be
cached for 60 seconds. Missing data means unavailable, not zero usage.

## 4. Choose whether to show advice

Advice is enabled by default. These requests override it for a single call:

- “Show my subscription usage without advice.”
- “Show my usage and include subscription advice.”

To disable it by default for Codex launched from a shell:

```bash
export SUB_USAGE_ADVICE=off
```

Add that export to your shell configuration for future terminals. Restart Codex.
Set it to `on` to re-enable; per-call requests take precedence. Supported values
are `on/off`, `true/false`, and `1/0`. Other values produce a configuration error.
Disabling advice does not disable quota reporting.

Advice is a review signal, not a purchase recommendation:

| Signal | Meaning |
| --- | --- |
| `consider_higher` | At least 95% already used, or a projection of at least 90% after one day of the weekly period. |
| `consider_lower` | Projection at most 30% after four days, unless a reported session/five-hour quota is at least 90% used. |
| `monitor` | No strong change signal, or short-window pressure makes a downgrade signal unsuitable. |
| `insufficient_data` | Missing/invalid weekly reset data or too early in the week for a pace signal. |

Projection assumes constant usage over a seven-day window. It can exceed 100%
and can be misleading during bursts or immediately after a reset. No history
is retained. Confirm several representative weeks before downgrading, and check
current plan availability, features, and limits before changing either way.
Monthly-only quotas do not receive weekly advice.

## Troubleshooting

| Symptom | What to check or do |
| --- | --- |
| Plugin/tool missing | Confirm installed/enabled with the listing command above. Start a new session in the same environment where you installed it. |
| `uv` not found or MCP startup fails | Confirm `uv --version` works in the environment launching Codex. Allow the first dependency download to finish; check network access and retry in a new session. |
| Works in terminal but not Codex | The launcher may not inherit your credential variables. Launch Codex from that terminal. Check only whether variables are set, never print token values. |
| Missing/unreadable credentials | Check the provider path override and file permissions. Use a subscription login, not an API billing key. |
| HTTP 401 or 403 | Renew the provider's login/key and confirm account access. The plugin cannot repair expired or rejected credentials. A 403 can also indicate provider access restrictions. |
| HTTP 429 | Stop repeated checks and wait. The MCP process honors longer Retry-After delays, capped at one day. Restarting repeatedly defeats that cache. |
| Timeout/network error | Check internet connectivity, DNS, VPN/proxy, and provider availability. Requests time out after 15 seconds. |
| One provider fails | Ask for a working provider individually while resolving the failed account. |
| Ollama has monthly usage but no weekly quota | Your account may use a monthly credit plan. Monthly utilization is intentionally not labeled weekly. |
| Unknown response/no recognized quota | The provider may have changed its response format. Update the plugin and report the sanitized message if it persists. |
| Advice missing | Check SUB_USAGE_ADVICE and your per-call request. Missing weekly/reset data prevents a usable pace estimate. |
| Invalid SUB_USAGE_ADVICE | Set it to `on` or `off`, or unset it to restore the default, then restart Codex. |
| Dashboard percentage differs | Compare account, observation time, and period. Used versus remaining are complements. Claude's displayed and precise utilization can differ; this plugin uses displayed utilization. |
| Reset time appears different | The tool returns UTC; chat may convert to your timezone. Compare timezone labels. |

## Update or uninstall

For a GitHub marketplace installation:

```bash
codex plugin marketplace upgrade rford-subscriptions
codex plugin add subscription-usage@rford-subscriptions
```

Start a new session after updating. If your marketplace was registered from a
local directory, update that source directory instead, then rerun plugin add.

To uninstall:

```bash
codex plugin remove subscription-usage@rford-subscriptions
```

This does not delete provider credentials or cancel subscriptions. Remove any
optional environment settings yourself if you no longer need them.

## Source-based diagnostics and support

The following commands require a source checkout; marketplace installation
alone does not put these relative paths in your current directory:

```bash
git clone https://github.com/swdatasci/subscription-usage-plugin.git
cd subscription-usage-plugin
python3 plugins/subscription-usage/scripts/usage.py --provider codex --no-advice
uv run --script verify_live.py
```

The first command reads one real provider without MCP. The verifier reads all
three real providers and checks MCP startup, discovery, percentages, reset
format, cache reuse, input validation, and advice toggling. It requires valid
credentials for all three; an unconfigured provider can fail this full check
without meaning the configured providers are broken. It is not a complete test
suite for every advice boundary, provider failure mode, or operating system.

When opening an issue, include your OS, Codex/uv/Python versions, installed
plugin version, failing provider, sanitized error/status, and whether the direct
script works. Do not attach auth files, environment dumps, HTTP authorization
headers, raw provider responses, or unreviewed logs. Quota output can also reveal
personal usage patterns; share only what is needed to explain the problem.
