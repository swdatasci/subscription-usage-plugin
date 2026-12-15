# Use the same data source as Noctalia

Version 0.3.0 adds an optional `ai-usagebar` backend. The Noctalia
[AI Usage plugin](https://noctalia.dev/plugins/community/ai-usagebar) also runs
`ai-usagebar usage --json`. Both can therefore use the same CLI configuration,
accounts and provider caches **when running in the same user environment**.
WSL does not automatically share your Arch installation or its caches.

## Setup

1. Install [ai-usagebar](https://github.com/akitaonrails/ai-usagebar) using its
   installation instructions. This adapter was verified with release **1.59.0**,
   JSON schema version **1**; other versions have not been live-tested.
2. Configure the CLI providers in `~/.config/ai-usagebar/config.toml`, or reuse
   the configuration already used by your Noctalia widget. Check
   `ai-usagebar usage --json` locally. Do not paste its full output into chat or
   issues: it can include account names and other personal information.
3. Set the backend before starting Codex:

```bash
export SUB_USAGE_BACKEND=ai-usagebar
```

Start a new Codex session and ask “Show my weekly subscription usage.” To use
this backend for one request, ask “Show usage from ai-usagebar”; the MCP tool
accepts `backend: "ai-usagebar"`. `backend: "direct"` selects the original API
reader. Omitted/null honors the environment default, which is **direct**.
There is no silent fallback on CLI failure.

Optional settings (paths are examples):

```bash
export SUB_USAGE_AI_USAGEBAR_BIN="/absolute/path/to/ai-usagebar"
export SUB_USAGE_AI_USAGEBAR_CONFIG="/absolute/path/to/config.toml"
```

The executable setting is a path/name, not a shell command; arguments in it are
not interpreted. Without overrides the adapter uses `ai-usagebar` on PATH and
its normal configuration. XDG_CONFIG_HOME/XDG_CACHE_HOME are forwarded by the
Codex compatibility manifest. The plugin does not edit CLI settings.

## Provider and account mapping

| Plugin provider | Default exact CLI report ID | Override variable |
| --- | --- | --- |
| codex | openai | SUB_USAGE_AI_USAGEBAR_CODEX_ID |
| claude | anthropic | SUB_USAGE_AI_USAGEBAR_CLAUDE_ID |
| ollama | ollama | SUB_USAGE_AI_USAGEBAR_OLLAMA_ID |

For a named Codex account whose CLI report ID is `openai@work`:

```bash
export SUB_USAGE_AI_USAGEBAR_CODEX_ID='openai@work'
```

Copy the exact ID from your local report. The adapter does not choose the first
account, aggregate accounts, or substitute another account when the configured
ID is absent. Missing/duplicate IDs return unavailable.

## Behavior and privacy

- The CLI runs once for a report, cached in the MCP process for 60 seconds.
  Provider filtering occurs **after** the report: even a Codex-only request can
  refresh every provider enabled in the CLI config. Disable unrelated CLI
  providers if you want to avoid those reads.
- The CLI owns credentials, possible OAuth refresh, disk caches and configured
  notifications. Its behavior is different from the direct reader, which does
  not refresh credentials. This adapter does not request `--trend` or
  `--priorities`, change subscriptions, or run inference.
- Advice remains optional through `include_advice` or SUB_USAGE_ADVICE.
- Source is labeled `ai-usagebar`; checked_at is the CLI's fetched_at timestamp.
  retrieved_at records when this plugin collected the report. Stale/error
  readings may retain historical percentages, but never produce tier advice.
- Missing timestamps, readings older than five minutes, timestamps more than
  one minute in the future, or elapsed reset times suppress current-status
  reporting and advice. No stale percentage is reset to an invented zero.
- Only recognized overall Codex/Claude/Ollama quota labels are mapped. Weekly
  windows must explicitly report 604800 seconds. Model pools, grouped quotas,
  refill budgets, extra spend, review quotas and unknown labels are excluded.
  Ollama monthly windows remain monthly and do not receive weekly advice.
- The adapter prefers percent_precise when present, otherwise percent. The CLI
  may round values (for example, 8.61% direct usage can appear as 9%). It does not
  reconstruct missing precision or use formatted display strings as numbers.
- Only normalized quota fields leave the adapter. Raw stderr, error strings,
  account display names and raw reports are not returned or saved by it.
- Upstream source was consulted to implement the JSON contract; no upstream
  source or executable is bundled/copied into this plugin. The separately
  installed CLI retains its own MIT license and notices.

## Troubleshooting

| Message/symptom | Action |
| --- | --- |
| Executable not found | Install the CLI in the environment running Codex or set its absolute executable path. |
| Could not produce a report | Run the CLI locally and check its config/providers. The adapter deliberately does not echo raw errors. |
| Unsupported schema/metrics | Check CLI version. The adapter supports schema 1 and known quota fields; it fails visibly rather than guessing. |
| No unique matching account | Enable the provider and set its exact ID using the table above. |
| Stale or historical reading | Check CLI/provider errors, cooldown and fetched_at locally. Wait for a successful refresh before considering advice. |
| 45-second timeout | Reduce enabled CLI providers or resolve the slow provider. No direct API fallback occurs. |
| Different from Noctalia | Compare user environment, config path, account ID, timestamp, and used-versus-remaining display mode. |

## Verification and limits

From a source checkout, with the CLI configured for all three providers:

```bash
SUB_USAGE_BACKEND=ai-usagebar uv run --script verify_live.py
python3 verify_usagebar_live.py
```

Both checks use real credentials and real CLI/provider reads. The first verifies
MCP discovery, quota fields, cache stability and advice toggling. The second
compares normalization to the same real CLI report and checks an absent account
and missing executable without contacting unrelated direct APIs.

Verified in WSL with ai-usagebar 1.59.0 and all three real weekly quotas. Monthly
plans, named-account success, stale/error provider responses and Noctalia UI
integration have not been live-tested. No claim of complete platform or failure
coverage is made. See the [user guide](USER_GUIDE.md) for general troubleshooting.
