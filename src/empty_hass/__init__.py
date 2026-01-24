"""Run Home Assistant with a pre-onboarded empty configuration."""

import shutil
import sys
import tempfile
from pathlib import Path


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


def main() -> int:
    """Run empty-hass."""
    args = sys.argv[1:]

    # Reject --config/-c (the only arg we intercept)
    for arg in args:
        if arg in ("-c", "--config") or arg.startswith("--config="):
            print("Error: --config is not supported by empty-hass.", file=sys.stderr)
            print(
                "empty-hass creates its own temporary configuration directory.",
                file=sys.stderr,
            )
            return 1

    # Create temporary directory
    with tempfile.TemporaryDirectory(prefix="empty-hass-") as temp_dir:
        temp_path = Path(temp_dir)

        print(f"Setting up configuration in {temp_path}...")
        prepare_config_dir(temp_path)

        # Importing HA can take a bit as it does first-time compile,
        # so do it after we print that we're creating config to give user feedback.
        from homeassistant import __main__ as hass_main

        print("Starting Home Assistant...")
        sys.argv = ["hass", "--config", str(temp_path)] + args
        return hass_main.main()


if __name__ == "__main__":
    sys.exit(main())
