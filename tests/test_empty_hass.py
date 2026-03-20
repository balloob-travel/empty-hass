"""Tests for empty-hass."""

import logging
import subprocess
import sys
import time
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


def test_main_prints_access_token(monkeypatch, capsys):
    """Test that the CLI can print the long-lived access token."""
    monkeypatch.setattr(sys, "argv", ["empty-hass", "--print-access-token"])

    assert main() == 0
    assert capsys.readouterr().out == f"{LONG_LIVED_ACCESS_TOKEN}\n"
