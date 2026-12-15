# AI subscription usage plugin for Codex

**Start here:** [Onboarding and troubleshooting guide](plugins/subscription-usage/docs/USER_GUIDE.md).

See [the plugin README](plugins/subscription-usage/README.md) for setup,
credentials, supported quotas, and limitations.

```bash
codex plugin marketplace add swdatasci/subscription-usage-plugin
codex plugin add subscription-usage@rford-subscriptions
```

The marketplace and verifier stay in this repository. The distributable plugin
is the self-contained `plugins/subscription-usage` directory. Export archives
must exclude Python caches, credentials, and the marketplace wrapper.

Current version: **0.3.0**, including weekly usage pace signals for reviewing subscription tiers. Start a new Codex session after installation.

Use the same data source as Noctalia: [ai-usagebar integration](plugins/subscription-usage/docs/AI_USAGEBAR.md).
