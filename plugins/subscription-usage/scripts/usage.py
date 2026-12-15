#!/usr/bin/env python3
"""Read subscription quotas without inference requests or credential changes."""
import argparse
import concurrent.futures
import datetime as dt
import json
import math
import os
from pathlib import Path
import threading
import time
import urllib.error
import urllib.request

PROVIDERS = ("codex", "claude", "ollama")
ENDPOINTS = {
    "codex": "https://chatgpt.com/backend-api/wham/usage",
    "claude": "https://api.anthropic.com/api/oauth/usage",
    "ollama": "https://ollama.com/api/balance",
}
_cache = {}
_lock = threading.Lock()


class UsageError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward subscription credentials to a redirect destination.
        return None


def number(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        return None
    return float(value) if math.isfinite(value) else None


def timestamp(value):
    try:
        if number(value) is not None:
            return dt.datetime.fromtimestamp(value, dt.timezone.utc).isoformat()
        if isinstance(value, str):
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo:
                return parsed.astimezone(dt.timezone.utc).isoformat()
    except (ValueError, OverflowError, OSError):
        pass
    return None


def window(label, used, reset):
    pct = number(used)
    if pct is None or not 0 <= pct <= 100:
        return None
    return {"period": label, "used_percent": round(pct, 2),
            "remaining_percent": round(100 - pct, 2), "resets_at": timestamp(reset)}


def read_credentials(path):
    try:
        data = json.loads(Path(path).expanduser().read_text())
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    raise UsageError("Credentials are missing or unreadable. Sign in with the provider CLI or configure the documented credential path.")


def headers(provider):
    extra = {}
    if provider == "codex":
        root = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
        auth = read_credentials(os.environ.get("SUB_USAGE_CODEX_AUTH_FILE", str(root / "auth.json")))
        tokens = auth.get("tokens") or {}
        token = tokens.get("access_token")
        if tokens.get("account_id"):
            extra["ChatGPT-Account-Id"] = tokens["account_id"]
    elif provider == "claude":
        token = os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")
        if not token:
            root = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude")))
            auth = read_credentials(os.environ.get("SUB_USAGE_CLAUDE_AUTH_FILE", str(root / ".credentials.json")))
            token = (auth.get("claudeAiOauth") or {}).get("accessToken")
        extra["anthropic-beta"] = "oauth-2025-04-20"
    else:
        token = os.environ.get("OLLAMA_API_KEY")
        if not token and os.environ.get("SUB_USAGE_OLLAMA_KEY_FILE"):
            try:
                token = Path(os.environ["SUB_USAGE_OLLAMA_KEY_FILE"]).expanduser().read_text().strip()
            except OSError:
                raise UsageError("The configured Ollama key file could not be read.") from None
    if not isinstance(token, str) or not token:
        raise UsageError("No subscription credential available. Use a ChatGPT/Claude subscription login, or set OLLAMA_API_KEY for Ollama.")
    return {"Authorization": "Bearer " + token, "Accept": "application/json",
            "User-Agent": "subscription-usage/0.1.0", **extra}


def normalize(provider, data):
    windows = []
    if provider == "codex":
        limits = data.get("rate_limit") or {}
        for key in ("primary_window", "secondary_window"):
            item = limits.get(key) or {}
            seconds = item.get("limit_window_seconds")
            label = {604800: "weekly", 18000: "five_hour"}.get(seconds)
            if label:
                windows.append(window(label, item.get("used_percent"), item.get("reset_at")))
    elif provider == "claude":
        for key, label in (("seven_day", "weekly"), ("five_hour", "five_hour"),
                           ("seven_day_sonnet", "weekly_sonnet"), ("seven_day_opus", "weekly_opus")):
            item = data.get(key) or {}
            # Match the provider's displayed utilization; do not mix precision fields.
            windows.append(window(label, item.get("utilization"), item.get("resets_at")))
    else:
        included = data.get("included") or {}
        for key in ("weekly", "session"):
            item = included.get(key) or {}
            remaining = number(item.get("remaining_percent"))
            if remaining is not None:
                windows.append(window(key, 100 - remaining, item.get("resets_at")))
        allowance = number(included.get("allowance_usd"))
        balance = number(included.get("balance_usd"))
        if allowance is not None and allowance > 0 and balance is not None:
            windows.append(window("monthly", 100 * (allowance - balance) / allowance,
                                  (included.get("period") or {}).get("until")))
    return [w for w in windows if w is not None]


def advise(result):
    advice = {"signal": "insufficient_data", "message": "No usable weekly usage/reset pair for a pace estimate.",
              "basis": "Single current weekly window; assumes steady usage and a seven-day reset cycle. No history retained."}
    weekly = next((w for w in result["windows"] if w["period"] == "weekly"), None)
    if not weekly or not weekly["resets_at"]:
        return advice
    now = dt.datetime.fromisoformat(result["checked_at"])
    reset = dt.datetime.fromisoformat(weekly["resets_at"])
    remaining = (reset - now).total_seconds() / 86400
    elapsed = 7 - remaining
    if not 0 < elapsed < 7:
        return advice
    used = weekly["used_percent"]
    projected = used * 7 / elapsed
    advice.update(days_elapsed=round(elapsed, 2), days_until_reset=round(remaining, 2),
                  projected_weekly_used_percent=round(projected, 1))
    if used >= 95:
        advice.update(signal="consider_higher", message="Weekly quota is nearly exhausted. Consider a higher tier if this regularly interrupts your work.")
    elif elapsed < 1:
        advice.update(message="Less than one day into the weekly window; too early for a tier signal.")
    elif projected >= 90:
        advice.update(signal="consider_higher", message="High usage pace: on track to use at least 90% of the weekly quota. Review a higher tier if this pace persists or limits interrupt work.")
    elif elapsed >= 4 and projected <= 30:
        advice.update(signal="consider_lower", message="Low usage pace: on track to use at most 30% of the weekly quota. Consider a lower tier if this repeats over several representative weeks and its features and limits meet your needs.")
    else:
        advice.update(signal="monitor", message="No strong tier-change signal at this point in the week; continue monitoring.")
    advice["short_window_pressure"] = any(w["used_percent"] >= 90 for w in result["windows"] if w["period"] in ("session", "five_hour"))
    if advice["signal"] == "consider_lower" and advice["short_window_pressure"]:
        advice.update(signal="monitor", message="Weekly pace is low, but a short-window quota is nearly exhausted. Review burst usage before considering a lower tier.")
    return advice


def fetch(provider):
    result = {"provider": provider, "source": ENDPOINTS[provider],
              "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "weekly_used_percent": None, "windows": [], "status": "unavailable"}
    ttl = 60
    try:
        request = urllib.request.Request(ENDPOINTS[provider], headers=headers(provider))
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as response:
            data = json.loads(response.read(1_000_001))
        if not isinstance(data, dict):
            raise UsageError("Provider returned an unexpected response format.")
        result["windows"] = normalize(provider, data)
        weekly = next((w for w in result["windows"] if w["period"] == "weekly"), None)
        if weekly:
            result.update(status="ok", weekly_used_percent=weekly["used_percent"])
        elif result["windows"]:
            result.update(status="no_weekly_quota", message="Provider returned other quota periods, but no weekly percentage.")
        else:
            result["message"] = "Provider returned no recognized percentage quota. Missing data is not zero usage."
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            message = "Authentication rejected. Renew the provider login or API key; credentials were not modified."
        elif exc.code == 429:
            message = "Provider rate limit reached; retry later."
            retry = exc.headers.get("Retry-After", "60")
            try:
                ttl = max(60, min(86400, int(retry)))
            except ValueError:
                parsed = __import__("email.utils", fromlist=["parsedate_to_datetime"])
                try:
                    ttl = max(60, min(86400, parsed.parsedate_to_datetime(retry).timestamp() - time.time()))
                except (TypeError, ValueError, OverflowError):
                    pass
        else:
            message = f"Usage endpoint returned HTTP {exc.code}."
        result.update(message=message, http_status=exc.code)
    except UsageError as exc:
        result["message"] = str(exc)
    except (urllib.error.URLError, TimeoutError, OSError):
        result["message"] = "Could not reach the usage endpoint within the timeout."
    except (ValueError, TypeError, AttributeError):
        result["message"] = "Provider response or credentials have an unsupported format."
    # Only normalized, allowlisted usage data leaves this function.
    return result, ttl


def get_usage(provider="all", include_advice=None, backend=None):
    if provider not in (*PROVIDERS, "all"):
        raise ValueError("provider must be all, codex, claude, or ollama")
    if include_advice is None:
        setting = os.environ.get("SUB_USAGE_ADVICE", "on").strip().lower()
        if setting not in ("on", "off", "true", "false", "1", "0"):
            raise ValueError("SUB_USAGE_ADVICE must be on/off, true/false, or 1/0")
        include_advice = setting in ("on", "true", "1")
    if not isinstance(include_advice, bool):
        raise ValueError("include_advice must be a boolean or null")
    backend = backend or os.environ.get("SUB_USAGE_BACKEND", "direct")
    if backend not in ("direct", "ai-usagebar"):
        raise ValueError("backend must be direct or ai-usagebar")
    selected = PROVIDERS if provider == "all" else (provider,)
    with _lock:
        if backend == "ai-usagebar":
            from usagebar import get_rows
            rows = get_rows(selected, window, timestamp, number)
            if include_advice:
                for row in rows:
                    row["advice"] = advise(row) if row["status"] == "ok" else {"signal": "insufficient_data", "message": "Fresh overall weekly quota is required for advice."}
            return {"providers": rows, "cache_seconds": 60, "advice_enabled": include_advice, "backend": backend}
        pending = [p for p in selected if p not in _cache or time.monotonic() >= _cache[p][0]]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for p, (result, ttl) in zip(pending, pool.map(fetch, pending)):
                _cache[p] = (time.monotonic() + ttl, result)
        # Compose advice outside the cache so toggling never leaks prior advice
        # or triggers another provider request.
        rows = [dict(_cache[p][1]) for p in selected]
        if include_advice:
            for row in rows:
                row["advice"] = advise(row)
        return {"providers": rows, "cache_seconds": 60, "advice_enabled": include_advice}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("all", *PROVIDERS), default="all")
    parser.add_argument("--advice", action=argparse.BooleanOptionalAction, default=None,
                        help="Enable advice, or use --no-advice; defaults to SUB_USAGE_ADVICE (on).")
    parser.add_argument("--backend", choices=("direct", "ai-usagebar"), default=None)
    args = parser.parse_args()
    print(json.dumps(get_usage(args.provider, args.advice, args.backend), indent=2))
