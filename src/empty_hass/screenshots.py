"""Capture Playwright screenshots from a temporary empty-hass instance."""

from __future__ import annotations

import argparse
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from . import LONG_LIVED_ACCESS_TOKEN, prepare_config_dir, wait_for_homeassistant_ready


@dataclass(frozen=True)
class ScreenshotTarget:
    """Viewport settings for a screenshot target."""

    name: str
    viewport: dict[str, int]
    is_mobile: bool = False
    has_touch: bool = False
    device_scale_factor: float = 1


DEFAULT_SCREENSHOT_TARGETS = (
    ScreenshotTarget(
        name="mobile",
        viewport={"width": 390, "height": 844},
        is_mobile=True,
        has_touch=True,
        device_scale_factor=3,
    ),
    ScreenshotTarget(
        name="ipad",
        viewport={"width": 820, "height": 1180},
        is_mobile=True,
        has_touch=True,
        device_scale_factor=2,
    ),
    ScreenshotTarget(
        name="desktop",
        viewport={"width": 1440, "height": 1200},
        device_scale_factor=1,
    ),
)
DEFAULT_COLOR_SCHEMES = ("light", "dark")


def _find_free_port() -> int:
    """Find a free localhost TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _normalize_path(path: str) -> str:
    """Normalize a Home Assistant route path."""
    path = path.strip() or "/"
    return path if path.startswith("/") else f"/{path}"


def _slugify_path(path: str) -> str:
    """Convert a route path into a filename-safe stem."""
    normalized = _normalize_path(path).strip("/")
    if not normalized:
        return "root"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", normalized).strip("-") or "root"


def _build_auth_tokens(base_url: str) -> dict[str, str | int | None]:
    """Build frontend auth tokens for a long-lived token session."""
    return {
        "hassUrl": base_url,
        "clientId": None,
        "expires": int(time.time() * 1000) + 1000000000000,
        "refresh_token": "",
        "access_token": LONG_LIVED_ACCESS_TOKEN,
        "expires_in": 1000000000,
    }


def _append_server_port(config_dir: Path, port: int) -> None:
    """Set the HTTP server port for the temporary instance."""
    config_yaml = config_dir / "configuration.yaml"
    with config_yaml.open("a") as file:
        file.write(f"\nhttp:\n  server_port: {port}\n")


def _output_path(
    route_path: str, target: ScreenshotTarget, color_scheme: str, output_dir: Path
) -> Path:
    """Build the output path for a screenshot."""
    stem = _slugify_path(route_path)
    return output_dir / f"{stem}-{target.name}-{color_scheme}.png"


def _capture_browser_screenshots(
    base_url: str, route_path: str, output_dir: Path
) -> list[Path]:
    """Capture screenshots for all default targets and color schemes."""
    tokens = json.dumps(_build_auth_tokens(base_url))
    output_paths: list[Path] = []

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for target in DEFAULT_SCREENSHOT_TARGETS:
                for color_scheme in DEFAULT_COLOR_SCHEMES:
                    context = browser.new_context(
                        viewport=target.viewport,
                        color_scheme=color_scheme,
                        is_mobile=target.is_mobile,
                        has_touch=target.has_touch,
                        device_scale_factor=target.device_scale_factor,
                    )
                    context.add_init_script(
                        script=f"""
const tokens = {tokens};
window.__tokenCache = {{ tokens, writeEnabled: true }};
window.localStorage.setItem("hassTokens", JSON.stringify(tokens));
"""
                    )
                    page = context.new_page()
                    page.goto(
                        f"{base_url}{route_path}",
                        wait_until="domcontentloaded",
                        timeout=120000,
                    )
                    page.wait_for_selector("home-assistant", timeout=120000)
                    page.wait_for_timeout(1500)
                    screenshot_path = _output_path(
                        route_path, target, color_scheme, output_dir
                    )
                    page.screenshot(path=str(screenshot_path), full_page=True)
                    output_paths.append(screenshot_path)
                    context.close()
            browser.close()
    except PlaywrightError as err:
        if "Executable doesn't exist" in str(err):
            raise RuntimeError(
                "Playwright Chromium is not installed. Run "
                f"'{sys.executable} -m playwright install chromium' and try again."
            ) from err
        raise

    return output_paths


def _terminate_process(proc: subprocess.Popen) -> None:
    """Terminate a Home Assistant subprocess cleanly."""
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def capture_screenshots(
    route_path: str,
    *,
    output_dir: Path | None = None,
    port: int | None = None,
) -> list[Path]:
    """Start a temporary Home Assistant instance and capture screenshots."""
    output_dir = output_dir or Path.cwd()
    route_path = _normalize_path(route_path)
    port = port or _find_free_port()

    with tempfile.TemporaryDirectory(prefix="empty-hass-screenshot-") as temp_dir:
        config_dir = Path(temp_dir)
        prepare_config_dir(config_dir)
        _append_server_port(config_dir, port)

        proc = subprocess.Popen(
            [sys.executable, "-m", "homeassistant", "--config", str(config_dir)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_for_homeassistant_ready(port=port, timeout=120)
            return _capture_browser_screenshots(
                f"http://127.0.0.1:{port}", route_path, output_dir
            )
        finally:
            _terminate_process(proc)


def main() -> int:
    """CLI entrypoint for Playwright screenshots."""
    parser = argparse.ArgumentParser(
        description="Start empty-hass and capture screenshots for a route."
    )
    parser.add_argument("path", help="Home Assistant path, for example /lovelace/default_view")
    parser.add_argument(
        "--port",
        type=int,
        help="Port for the temporary Home Assistant instance. Defaults to a free port.",
    )
    args = parser.parse_args()

    screenshot_paths = capture_screenshots(args.path, output_dir=Path.cwd(), port=args.port)
    for screenshot_path in screenshot_paths:
        print(screenshot_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
