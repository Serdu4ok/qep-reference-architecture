"""Runtime settings for the demo backend, read once at startup."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

# Multiplier applied to every base delay below.
PROFILE_SCALES: dict[str, float] = {
    "realistic": 1.0,  # ~15 minutes per full order lifecycle
    "fast": 0.01,  # ~10 seconds — local development and CI
    "instant": 0.0,  # no waiting at all — unit tests
}

# Base delays in seconds for the "realistic" profile. Synchronous steps
# stay well under a typical 30s HTTP client timeout; anything slower is
# a background step (202 Accepted, finished later, must be polled).
SYNC_STEP_DELAYS: dict[str, float] = {
    "login": 1,
    "create_customer": 5,
    "add_address": 10,
    "add_payment_method": 15,
    "list_products": 2,
    "create_order": 5,
    "add_item": 5,
    "apply_promotion": 5,
    "submit_order": 5,
    "authorize_payment": 20,
}
BACKGROUND_STEP_DELAYS: dict[str, float] = {
    "risk_check": 90,
    "reserve_inventory": 120,
    "generate_invoice": 90,
    "shipment": 360,
    "delivery": 120,
}
STEP_DELAYS: dict[str, float] = {
    **SYNC_STEP_DELAYS,
    **BACKGROUND_STEP_DELAYS,
}

FAIL_MODES = ("once", "always")


@dataclass(frozen=True)
class Settings:
    """
    All demo-backend behaviour that can be tuned without code changes.

    `fail_step` names one step from STEP_DELAYS that should fail —
    `once` per entity (so a retry or resume succeeds) or `always`.
    """

    profile: str = "fast"
    delay_scale: float = PROFILE_SCALES["fast"]
    jitter: float = 0.2
    fail_step: str | None = None
    fail_mode: str = "once"
    token_ttl_minutes: int = 60
    # Public demo credentials — fine for a local fake backend. A real
    # system would never ship default credentials.
    username: str = "qa_user"
    password: str = "qa_password"

    def __post_init__(self) -> None:
        if self.profile not in PROFILE_SCALES:
            raise ValueError(
                f"profile must be one of {sorted(PROFILE_SCALES)}, "
                f"got {self.profile!r}"
            )
        if self.delay_scale < 0:
            raise ValueError("delay_scale must be >= 0")
        if not 0 <= self.jitter < 1:
            raise ValueError("jitter must be in [0, 1)")
        if self.fail_step is not None and self.fail_step not in STEP_DELAYS:
            raise ValueError(
                f"fail_step must be one of {sorted(STEP_DELAYS)}, "
                f"got {self.fail_step!r}"
            )
        if self.fail_mode not in FAIL_MODES:
            raise ValueError(f"fail_mode must be one of {FAIL_MODES}")
        if self.token_ttl_minutes < 1:
            raise ValueError("token_ttl_minutes must be >= 1")

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        """Build settings from DEMO_* environment variables."""
        profile = env.get("DEMO_PROFILE", "fast").strip().lower()
        if profile not in PROFILE_SCALES:
            raise ValueError(
                f"DEMO_PROFILE must be one of {sorted(PROFILE_SCALES)}, "
                f"got {profile!r}"
            )
        default_jitter = 0.0 if profile == "instant" else 0.2
        return cls(
            profile=profile,
            delay_scale=_float(
                env, "DEMO_DELAY_SCALE", PROFILE_SCALES[profile]
            ),
            jitter=_float(env, "DEMO_JITTER", default_jitter),
            fail_step=env.get("DEMO_FAIL_STEP", "").strip() or None,
            fail_mode=env.get("DEMO_FAIL_MODE", "once").strip().lower(),
            token_ttl_minutes=int(env.get("DEMO_TOKEN_TTL_MINUTES", "60")),
            username=env.get("DEMO_USERNAME", cls.username),
            password=env.get("DEMO_PASSWORD", cls.password),
        )

    def public_view(self) -> dict:
        """Settings safe to expose over HTTP (no password)."""
        return {
            "profile": self.profile,
            "delay_scale": self.delay_scale,
            "jitter": self.jitter,
            "fail_step": self.fail_step,
            "fail_mode": self.fail_mode,
            "token_ttl_minutes": self.token_ttl_minutes,
        }


def _float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number, got {raw!r}") from exc
