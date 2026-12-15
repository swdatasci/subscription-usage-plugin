# AI subscription usage plugin for Codex

See [the plugin README](plugins/subscription-usage/README.md) for setup,
credentials, supported quotas, and limitations.

```bash
codex plugin marketplace add swdatasci/subscription-usage-plugin
codex plugin add subscription-usage@rford-subscriptions
uv run --script verify_live.py
```

The marketplace and verifier stay in this repository. The distributable plugin
is the self-contained `plugins/subscription-usage` directory. Export archives
must exclude Python caches, credentials, and the marketplace wrapper.

Current version: **0.2.2**, including weekly usage pace signals for reviewing subscription tiers. Start a new Codex session after installation.
