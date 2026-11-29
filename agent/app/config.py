"""Settings, read once from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    # LLM (DeepInfra, OpenAI-compatible endpoint)
    deepinfra_api_key: str = field(default_factory=lambda: os.environ.get("DEEPINFRA_API_KEY", ""))
    deepinfra_base_url: str = field(
        default_factory=lambda: os.environ.get("DEEPINFRA_BASE_URL", "https://api.deepinfra.com/v1/openai")
    )
    model: str = field(default_factory=lambda: os.environ.get("DEEPINFRA_MODEL", "meta-llama/Llama-3.3-70B-Instruct-Turbo"))
    # Optional cheaper/faster model for small steps (profile, review). Falls back to `model`.
    fast_model: str = field(default_factory=lambda: os.environ.get("DEEPINFRA_FAST_MODEL", ""))

    # Storage: empty -> in-memory (dev only)
    database_url: str = field(default_factory=lambda: os.environ.get("DATABASE_URL", ""))

    # Optional search provider for competitor research. Without a key DuckDuckGo HTML is used.
    brave_api_key: str = field(default_factory=lambda: os.environ.get("BRAVE_API_KEY", ""))
    # Google Places API (New) key for the reviews task. Without it visitors can paste reviews.
    google_places_api_key: str = field(default_factory=lambda: os.environ.get("GOOGLE_PLACES_API_KEY", ""))

    # Abuse protection for the public demo
    max_concurrent_runs: int = field(default_factory=lambda: _int("MAX_CONCURRENT_RUNS", 3))
    # step 1 + a few demos per visitor
    runs_per_ip_per_hour: int = field(default_factory=lambda: _int("RUNS_PER_IP_PER_HOUR", 20))
    # requests from these IPs (the server itself, for the deploy self-test) are not rate limited
    rate_limit_exempt: str = field(default_factory=lambda: os.environ.get("RATE_LIMIT_EXEMPT_IPS", "127.0.0.1,::1"))
    run_timeout_s: int = field(default_factory=lambda: _int("RUN_TIMEOUT_S", 240))
    max_upload_mb: int = field(default_factory=lambda: _int("MAX_UPLOAD_MB", 8))
    # pages read per website in step 1 (homepage + up to two link levels, 8 requests at a time)
    max_pages: int = field(default_factory=lambda: _int("MAX_PAGES", 30))
    retention_days: int = field(default_factory=lambda: _int("RETENTION_DAYS", 14))

    # Salt for hashing visitor IPs (we never store raw IPs)
    ip_salt: str = field(default_factory=lambda: os.environ.get("IP_SALT", "change-me"))
    # New-lead notifications (both optional): e-mail via SMTP and/or a webhook (Slack, Discord, ntfy, Make, n8n…)
    smtp_host: str = field(default_factory=lambda: os.environ.get("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: _int("SMTP_PORT", 587))
    smtp_user: str = field(default_factory=lambda: os.environ.get("SMTP_USER", ""))
    smtp_pass: str = field(default_factory=lambda: os.environ.get("SMTP_PASS", ""))
    smtp_from: str = field(default_factory=lambda: os.environ.get("SMTP_FROM", ""))
    lead_notify_to: str = field(default_factory=lambda: os.environ.get("LEAD_NOTIFY_TO", ""))
    lead_webhook_url: str = field(default_factory=lambda: os.environ.get("LEAD_WEBHOOK_URL", ""))
    site_url: str = field(default_factory=lambda: os.environ.get("SITE_URL", "https://slimmekoppenzonderkoppijn.nl"))

    # Shared secret that protects the lead list endpoint
    admin_token: str = field(default_factory=lambda: os.environ.get("ADMIN_TOKEN", ""))
    # Comma-separated origins allowed to call the API directly (Next proxies, so usually empty)
    cors_origins: str = field(default_factory=lambda: os.environ.get("CORS_ORIGINS", ""))


settings = Settings()
