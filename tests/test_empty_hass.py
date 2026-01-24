"""Tests for empty-hass."""

import logging
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest

from empty_hass import prepare_config_dir

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


# Credentials from README
TEST_USERNAME = "test"
TEST_PASSWORD = "test"
LONG_LIVED_ACCESS_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiIyZWZkZGJjZmY0MzQ0NGRlYmUyMDhkNDUyM2RlNTIwMSIsImlhdCI6MTc2OTI4MjkyNiwiZXhwIjoyMDg0NjQyOTI2fQ.ZYSmLdcv5EfGCXrwO2Nd6bxHrxxU-7ieuE0ySwurU9A"
HA_PORT = 8123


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
            TEST_USERNAME,
            TEST_PASSWORD,
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert "Auth valid" in result.stdout, (
        f"Auth validation failed: {result.stdout} {result.stderr}"
    )
