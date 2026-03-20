"""Tests for empty-hass."""

import logging
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest

from empty_hass import (
    LONG_LIVED_ACCESS_TOKEN,
    PASSWORD,
    USERNAME,
    prepare_config_dir,
    wait_for_homeassistant_ready,
)
from empty_hass.screenshots import (
    DEFAULT_COLOR_SCHEMES,
    DEFAULT_SCREENSHOT_TARGETS,
    _output_path,
    capture_screenshots,
)

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

HA_PORT = 8123


def wait_for_homeassistant(port: int = HA_PORT, timeout: int = 120) -> bool:
    """Wait for Home Assistant to be ready, return True if ready, False if timeout."""
    url = f"http://localhost:{port}/api/"
    start_time = time.time()

    while time.time() - start_time < timeout:
        try:
            req = Request(
                url,
                headers={"Authorization": f"Bearer {LONG_LIVED_ACCESS_TOKEN}"},
            )
            with urlopen(req, timeout=5) as response:
                if response.status == 200:
                    logger.debug("Home Assistant is ready")
                    return True
        except (URLError, TimeoutError, OSError) as e:
            logger.debug("Waiting for Home Assistant: %s", e)
        time.sleep(0.5)

    return False


@pytest.fixture(scope="session")
def running_homeassistant(tmp_path_factory):
    """Start Home Assistant with the overlay config for the test session."""
    config_dir = tmp_path_factory.mktemp("empty-hass-test")

    prepare_config_dir(config_dir)

    # Start Home Assistant
    proc = subprocess.Popen(
        [sys.executable, "-m", "homeassistant", "-c", str(config_dir)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    # Wait for Home Assistant to be ready
    if not wait_for_homeassistant():
        proc.terminate()
        proc.wait(timeout=10)
        pytest.fail("Home Assistant did not start in time")

    yield config_dir

    proc.terminate()
    proc.wait(timeout=10)


def test_index_not_redirected_to_onboarding(running_homeassistant):
    """Test that accessing / does not redirect to /onboarding.html."""
    req = Request(
        f"http://localhost:{HA_PORT}/",
        headers={"Authorization": f"Bearer {LONG_LIVED_ACCESS_TOKEN}"},
    )

    with urlopen(req, timeout=10) as response:
        # Should get 200, not 302 redirect to /onboarding.html
        assert response.status == 200
        # Also verify we didn't get redirected by checking the URL
        assert response.url == f"http://localhost:{HA_PORT}/"


def test_auth_validate_credentials(running_homeassistant):
    """Test that the test user credentials are valid."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "homeassistant",
            "--script",
            "auth",
            "-c",
            str(running_homeassistant),
            "validate",
            USERNAME,
            PASSWORD,
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert "Auth valid" in result.stdout, (
        f"Auth validation failed: {result.stdout} {result.stderr}"
    )


def test_wait_for_homeassistant_ready_times_out():
    """Test that waiting for Home Assistant can time out."""
    with pytest.raises(TimeoutError):
        wait_for_homeassistant_ready(port=9, timeout=0.01)


def test_output_path_uses_route_view_and_theme(tmp_path):
    """Test screenshot filenames are derived from route and view mode."""
    assert _output_path(
        "/lovelace/default_view",
        DEFAULT_SCREENSHOT_TARGETS[0],
        DEFAULT_COLOR_SCHEMES[0],
        tmp_path,
    ) == (tmp_path / "lovelace-default_view-mobile-light.png")


def test_capture_screenshots_creates_all_default_outputs(tmp_path, monkeypatch):
    """Test screenshot capture covers all default targets and themes."""
    config_dir = tmp_path / "config"
    created_paths = []

    class _TemporaryDirectoryStub:
        def __enter__(self):
            config_dir.mkdir()
            return str(config_dir)

        def __exit__(self, exc_type, exc, tb):
            return False

    class _ProcessStub:
        def __init__(self):
            self.terminated = False
            self.killed = False

        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            return 0

        def kill(self):
            self.killed = True

    class _PageStub:
        def goto(self, url, wait_until, timeout):
            self.last_url = url

        def wait_for_selector(self, selector, timeout):
            self.last_selector = selector

        def wait_for_timeout(self, timeout):
            self.last_timeout = timeout

        def screenshot(self, path, full_page):
            created_paths.append(Path(path))

    class _ContextStub:
        def __init__(self):
            self.page = _PageStub()

        def add_init_script(self, script):
            self.script = script

        def new_page(self):
            return self.page

        def close(self):
            return None

    class _BrowserStub:
        def __init__(self):
            self.contexts = []

        def new_context(self, **kwargs):
            context = _ContextStub()
            self.contexts.append((kwargs, context))
            return context

        def close(self):
            return None

    class _PlaywrightManagerStub:
        def __init__(self):
            self.browser = _BrowserStub()
            self.chromium = SimpleNamespace(launch=lambda: self.browser)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "empty_hass.screenshots.tempfile.TemporaryDirectory",
        lambda prefix="empty-hass-screenshot-": _TemporaryDirectoryStub(),
    )
    monkeypatch.setattr(
        "empty_hass.screenshots.prepare_config_dir",
        lambda path: (path / "configuration.yaml").write_text("default_config: true\n"),
    )
    monkeypatch.setattr(
        "empty_hass.screenshots.subprocess.Popen", lambda *args, **kwargs: _ProcessStub()
    )
    monkeypatch.setattr(
        "empty_hass.screenshots.wait_for_homeassistant_ready",
        lambda port, timeout: None,
    )
    monkeypatch.setattr(
        "empty_hass.screenshots.sync_playwright", lambda: _PlaywrightManagerStub()
    )

    screenshot_paths = capture_screenshots(
        "/lovelace/default_view", output_dir=tmp_path, port=12345
    )

    assert screenshot_paths == [
        tmp_path / "lovelace-default_view-mobile-light.png",
        tmp_path / "lovelace-default_view-mobile-dark.png",
        tmp_path / "lovelace-default_view-ipad-light.png",
        tmp_path / "lovelace-default_view-ipad-dark.png",
        tmp_path / "lovelace-default_view-desktop-light.png",
        tmp_path / "lovelace-default_view-desktop-dark.png",
    ]
    assert created_paths == screenshot_paths
    assert (config_dir / "configuration.yaml").read_text() == (
        "default_config: true\n"
        "\n"
        "http:\n"
        "  server_port: 12345\n"
    )
