"""`python -m demo_backend` — start the demo backend with uvicorn."""

import os

import uvicorn

from demo_backend.config import Settings


def main() -> None:
    # Validate DEMO_* settings up front so a typo fails immediately
    # instead of inside the first request.
    settings = Settings.from_env()
    port = int(os.environ.get("DEMO_PORT", "8000"))
    print(
        f"QEP Demo Backend — profile={settings.profile} "
        f"delay_scale={settings.delay_scale} "
        f"fail_step={settings.fail_step} port={port}"
    )
    uvicorn.run(
        "demo_backend.app:create_app",
        factory=True,
        host="0.0.0.0",
        port=port,
        log_level=os.environ.get("LOG_LEVEL", "info").lower(),
    )


if __name__ == "__main__":
    main()
