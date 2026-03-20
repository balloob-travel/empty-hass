"""Run Home Assistant with a pre-onboarded empty configuration."""

import json
import shutil
from contextlib import suppress
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

# Pre-configured credentials for the test user
USERNAME = "test"
PASSWORD = "test"
LONG_LIVED_ACCESS_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiIyZWZkZGJjZmY0MzQ0NGRlYmUyMDhkNDUyM2RlNTIwMSIsImlhdCI6MTc2OTI4MjkyNiwiZXhwIjoyMDg0NjQyOTI2fQ.ZYSmLdcv5EfGCXrwO2Nd6bxHrxxU-7ieuE0ySwurU9A"


def get_overlay_path() -> Path:
    """Get the path to the onboarded-config-overlay directory."""
    # When installed, the overlay is in share/empty-hass/onboarded-config-overlay
    share_path = Path(sys.prefix) / "share" / "empty-hass" / "onboarded-config-overlay"
    if share_path.exists():
        return share_path

    # For development, check relative to this file
    dev_path = Path(__file__).parent.parent.parent / "onboarded-config-overlay"
    if dev_path.exists():
        return dev_path

    raise RuntimeError("Could not find onboarded-config-overlay directory")


def prepare_config_dir(config_dir: Path) -> None:
    """Prepare a configuration directory with the pre-onboarded overlay."""
    from homeassistant.config import _write_default_config

    config_dir.mkdir(parents=True, exist_ok=True)
    _write_default_config(str(config_dir))

    # Copy overlay files on top
    overlay_path = get_overlay_path()
    shutil.copytree(overlay_path, config_dir, dirs_exist_ok=True)


def _wait_for_homeassistant_ready(port: int = 8123) -> None:
    """Poll Home Assistant API until it's running, then print the URL."""
    url = f"http://localhost:{port}"
    api_url = f"{url}/api/config"

    while True:
        try:
            req = Request(
                api_url,
                headers={"Authorization": f"Bearer {LONG_LIVED_ACCESS_TOKEN}"},
            )
            with urlopen(req, timeout=5) as response:
                if (
                    response.status == 200
                    and json.loads(response.read()).get("state") == "RUNNING"
                ):
                    print()
                    print(f"Home Assistant is ready: {url}")
                    print()
                    return
        except (URLError, TimeoutError, OSError, json.JSONDecodeError):
            pass
        time.sleep(0.5)


def _append_runtime_config(
    config_dir: Path, *, port: int | None, frontend_dev_repo: str | None
) -> None:
    """Append runtime-only configuration to configuration.yaml."""
    config_lines: list[str] = []

    if port is not None:
        config_lines.extend(["http:", f"  server_port: {port}"])

    if frontend_dev_repo is not None:
        config_lines.extend(
            [
                "frontend:",
                f"  development_repo: {json.dumps(frontend_dev_repo)}",
            ]
        )

    if not config_lines:
        return

    config_yaml = config_dir / "configuration.yaml"
    with config_yaml.open("a") as f:
        f.write("\n")
        f.write("\n".join(config_lines))
        f.write("\n")


def main() -> int:
    """Run empty-hass."""
    args = sys.argv[1:]

    # Handle --help to show credentials
    if "--help" in args or "-h" in args:
        print(
            "empty-hass: Run Home Assistant with a pre-onboarded empty configuration."
        )
        print()
        print("Credentials:")
        print(f"  Username: {USERNAME}")
        print(f"  Password: {PASSWORD}")
        print()
        print("Long-lived access token:")
        print(f"  {LONG_LIVED_ACCESS_TOKEN}")
        print()
        print("Options:")
        print("  --port PORT  Run Home Assistant on a custom port")
        print(
            "  --frontend-dev-repo PATH  Set frontend.development_repo in"
            " configuration.yaml"
        )
        print()
        print("All other arguments are passed through to Home Assistant.")
        print("Run 'hass --help' for Home Assistant options.")
        print()
        print("Note: --config/-c is not supported (empty-hass manages its own config).")
        return 0

    # Reject --config/-c (the only arg we intercept)
    for arg in args:
        if arg in ("-c", "--config") or arg.startswith("--config="):
            print("Error: --config is not supported by empty-hass.", file=sys.stderr)
            print(
                "empty-hass creates its own temporary configuration directory.",
                file=sys.stderr,
            )
            return 1

    # Parse --port argument
    port: int | None = None
    frontend_dev_repo: str | None = None
    filtered_args = []
    i = 0
    while i < len(args):
        if args[i] == "--port" and i + 1 < len(args):
            port = int(args[i + 1])
            i += 2
        elif args[i].startswith("--port="):
            port = int(args[i].split("=", 1)[1])
            i += 1
        elif args[i] == "--frontend-dev-repo" and i + 1 < len(args):
            frontend_dev_repo = args[i + 1]
            i += 2
        elif args[i].startswith("--frontend-dev-repo="):
            frontend_dev_repo = args[i].split("=", 1)[1]
            i += 1
        else:
            filtered_args.append(args[i])
            i += 1
    args = filtered_args

    # Create temporary directory
    with tempfile.TemporaryDirectory(prefix="empty-hass-") as temp_dir:
        temp_path = Path(temp_dir)

        print(f"Setting up configuration in {temp_path}...")
        prepare_config_dir(temp_path)

        _append_runtime_config(
            temp_path, port=port, frontend_dev_repo=frontend_dev_repo
        )

        print("Starting Home Assistant...")

        # Start background thread to notify when HA is ready
        ready_thread = threading.Thread(
            target=_wait_for_homeassistant_ready,
            args=(port or 8123,),
            daemon=True,
        )
        ready_thread.start()

        # Run Home Assistant as a subprocess using the same Python interpreter
        with suppress(KeyboardInterrupt):
            result = subprocess.run(
                [sys.executable, "-m", "homeassistant", "--config", str(temp_path)]
                + args
            )
            return result.returncode

        return 0


if __name__ == "__main__":
    sys.exit(main())
