"""The built app image starts and Asterisk accepts every section of the rendered config.

Runs only when ZVOICE_IMAGE names an image, e.g.:
    ZVOICE_IMAGE=zvoice-call:dev uv run pytest tests/test_image.py
It uses made-up Linphone credentials, so the house line will not sign in; that is not tested here.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

IMAGE: str | None = os.environ.get("ZVOICE_IMAGE")
DOCKER: list[str] = shlex.split(os.environ.get("ZVOICE_DOCKER", "docker"))
NAME: str = "zvoice-call-image-test"

pytestmark: pytest.MarkDecorator = pytest.mark.skipif(IMAGE is None, reason="set ZVOICE_IMAGE to test a built image")


def docker(*args: str) -> str:
    result: subprocess.CompletedProcess[str] = subprocess.run(
        [*DOCKER, *args], capture_output=True, text=True, check=False
    )
    return result.stdout + result.stderr


def asterisk(command: str) -> str:
    return docker("exec", NAME, "asterisk", "-rx", command)


@pytest.fixture(scope="module")
def container() -> Iterator[str]:
    assert IMAGE is not None
    data: str
    with tempfile.TemporaryDirectory() as data:
        options: dict[str, object] = {
            "house_account": "imagetest",
            "house_password": "not;a-real-password",
            "satellite_password": "not-a-real-satellite-password",
            "satellite_port": 5062,
            "family": [{"name": "Dad", "linphone": "dad.smith"}],
        }
        Path(data, "options.json").write_text(json.dumps(options), encoding="utf-8")
        docker("rm", "-f", NAME)
        # no host network: nothing here needs to reach the outside
        docker("run", "-d", "--name", NAME, "-v", f"{data}:/data", IMAGE)
        try:
            _attempt: int
            for _attempt in range(30):
                if "Fully Booted" in docker("logs", NAME) or "Asterisk Ready" in docker("logs", NAME):
                    break
                time.sleep(1)
            yield docker("logs", NAME)
        finally:
            # the container writes /data as root: hand it back so the folder can be removed
            docker("exec", NAME, "chown", "-R", f"{os.getuid()}:{os.getgid()}", "/data")
            docker("rm", "-f", NAME)


def test_launcher_accepted_the_settings(container: str) -> None:
    assert "z-voice Call: house line imagetest, satellites on UDP 5062, family: dad" in container


def test_asterisk_accepted_every_section(container: str) -> None:
    complaint: str
    for complaint in ("Could not create an object", "Could not find option", "declined to load"):
        assert complaint not in container


def test_call_modules_are_running(container: str) -> None:
    module: str
    for module in ("chan_pjsip.so", "res_srtp.so", "app_dial.so", "res_pjsip_outbound_registration.so"):
        assert "Running" in asterisk(f"module show like {module}")


def test_endpoints_and_rules_are_loaded(container: str) -> None:
    endpoints: str = asterisk("pjsip show endpoints")
    assert "satellites" in endpoints and "linphone" in endpoints
    assert "satellites" in asterisk("pjsip show aors")
    assert "Dial(PJSIP/dad.smith@linphone,45)" in asterisk("dialplan show dad@from-satellites")
    assert "sip:dad.smith@sip.linphone.org" in asterisk("dialplan show imagetest@from-linphone")
    satellites: str = asterisk("pjsip show endpoint satellites")
    acl_lines: list[list[str]] = [
        line.split() for line in satellites.splitlines() if line.split()[:1] in (["acl"], ["contact_acl"])
    ]
    assert acl_lines == [["acl", ":", "deny/permit"], ["contact_acl", ":", "deny/permit"]]


def test_password_never_logged(container: str) -> None:
    assert "not;a-real-password" not in container
    assert "not-a-real-satellite-password" not in container
