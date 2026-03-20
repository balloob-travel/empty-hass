"""Tests for empty-hass."""

import logging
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
    main,
    prepare_config_dir,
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


class _TemporaryDirectoryStub:
    """Minimal TemporaryDirectory replacement for unit tests."""

    def __init__(self, path):
        """Store the target path."""
        self._path = path

    def __enter__(self):
        """Return the configured path."""
        return str(self._path)

    def __exit__(self, exc_type, exc, tb):
        """Leave the directory in place for assertions."""
        return False


class _ThreadStub:
    """Minimal thread replacement for unit tests."""

    def __init__(self, *args, **kwargs):
        """Accept the threading.Thread signature."""

    def start(self):
        """Skip starting background work in unit tests."""


def test_main_appends_frontend_repo_to_configuration(tmp_path, monkeypatch):
    """Test that the frontend dev repo flag updates configuration.yaml."""
    frontend_repo = "/Users/paulus/dev/hass/frontend"
    captured = {}

    def fake_prepare_config_dir(config_dir):
        (config_dir / "configuration.yaml").write_text("default_config: true\n")

    def fake_run(cmd):
        captured["cmd"] = cmd
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(
        "empty_hass.tempfile.TemporaryDirectory",
        lambda prefix="empty-hass-": _TemporaryDirectoryStub(tmp_path),
    )
    monkeypatch.setattr("empty_hass.prepare_config_dir", fake_prepare_config_dir)
    monkeypatch.setattr("empty_hass.threading.Thread", _ThreadStub)
    monkeypatch.setattr("empty_hass.subprocess.run", fake_run)
    monkeypatch.setattr(
        sys,
        "argv",
        ["empty-hass", "--frontend-dev-repo", frontend_repo, "--debug"],
    )

    assert main() == 0
    assert captured["cmd"] == [
        sys.executable,
        "-m",
        "homeassistant",
        "--config",
        str(tmp_path),
        "--debug",
    ]
    assert (tmp_path / "configuration.yaml").read_text() == (
        "default_config: true\n"
        "\n"
        "frontend:\n"
        f'  development_repo: "{frontend_repo}"\n'
    )


def test_main_appends_port_and_frontend_repo_configuration(tmp_path, monkeypatch):
    """Test that runtime options are appended together in configuration.yaml."""
    frontend_repo = "/tmp/frontend repo"

    def fake_prepare_config_dir(config_dir):
        (config_dir / "configuration.yaml").write_text("default_config: true\n")

    monkeypatch.setattr(
        "empty_hass.tempfile.TemporaryDirectory",
        lambda prefix="empty-hass-": _TemporaryDirectoryStub(tmp_path),
    )
    monkeypatch.setattr("empty_hass.prepare_config_dir", fake_prepare_config_dir)
    monkeypatch.setattr("empty_hass.threading.Thread", _ThreadStub)
    monkeypatch.setattr(
        "empty_hass.subprocess.run", lambda cmd: SimpleNamespace(returncode=0)
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "empty-hass",
            "--port=1234",
            f"--frontend-dev-repo={frontend_repo}",
        ],
    )

    assert main() == 0
    assert (tmp_path / "configuration.yaml").read_text() == (
        "default_config: true\n"
        "\n"
        "http:\n"
        "  server_port: 1234\n"
        "frontend:\n"
        f'  development_repo: "{frontend_repo}"\n'
    )
