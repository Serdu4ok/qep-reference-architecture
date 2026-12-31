import pytest

from demo_backend.config import STEP_DELAYS, Settings


def test_defaults_to_fast_profile():
    settings = Settings.from_env({})

    assert (settings.profile, settings.delay_scale) == ("fast", 0.01)
    assert settings.fail_step is None


def test_realistic_profile_uses_full_delays_with_jitter():
    settings = Settings.from_env({"DEMO_PROFILE": "Realistic"})

    assert (settings.delay_scale, settings.jitter) == (1.0, 0.2)


def test_instant_profile_has_no_delay_or_jitter():
    settings = Settings.from_env({"DEMO_PROFILE": "instant"})

    assert (settings.delay_scale, settings.jitter) == (0.0, 0.0)


def test_explicit_scale_and_failure_overrides():
    settings = Settings.from_env(
        {
            "DEMO_DELAY_SCALE": "0.5",
            "DEMO_FAIL_STEP": "authorize_payment",
            "DEMO_FAIL_MODE": "ALWAYS",
        }
    )

    assert settings.delay_scale == 0.5
    assert (settings.fail_step, settings.fail_mode) == (
        "authorize_payment",
        "always",
    )


def test_realistic_base_delays_add_up_to_about_fifteen_minutes():
    # one item, so add_item runs once
    assert 13 * 60 <= sum(STEP_DELAYS.values()) <= 16 * 60


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({"DEMO_PROFILE": "slow"}, "DEMO_PROFILE"),
        ({"DEMO_DELAY_SCALE": "fast"}, "DEMO_DELAY_SCALE"),
        ({"DEMO_DELAY_SCALE": "-1"}, "delay_scale"),
        ({"DEMO_JITTER": "1.5"}, "jitter"),
        ({"DEMO_FAIL_STEP": "teleport"}, "fail_step"),
        ({"DEMO_FAIL_MODE": "sometimes"}, "fail_mode"),
        ({"DEMO_TOKEN_TTL_MINUTES": "0"}, "token_ttl_minutes"),
    ],
)
def test_invalid_settings_fail_fast(env, message):
    with pytest.raises(ValueError, match=message):
        Settings.from_env(env)


def test_public_view_hides_credentials():
    assert "password" not in Settings().public_view()
