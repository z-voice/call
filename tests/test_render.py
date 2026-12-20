"""The rendered Asterisk configuration carries every rule proven in testing."""

from __future__ import annotations

import json
import re
from pathlib import Path

from zvoice_call.options import Options
from zvoice_call.render import render

CERT: Path = Path("/data/tls/house.crt")
KEY: Path = Path("/data/tls/house.key")


def options(family: list[dict[str, str]] | None = None, house_password: str = "house-secret") -> Options:
    data: dict[str, object] = {
        "house_account": "smithhouse",
        "house_password": house_password,
        "satellite_password": "correct-horse-battery",
        "family": family if family is not None else [
            {"name": "Dad", "linphone": "dad.smith"},
            {"name": "Kid", "linphone": "kiddo"},
        ],
    }
    return Options.model_validate_json(json.dumps(data))


def section(text: str, name: str, kind: str) -> str:
    """The body of the [name] section whose type= is kind."""
    match: re.Match[str]
    for match in re.finditer(r"^\[(?P<name>[^\]]+)\]\n(?P<body>(?:(?!^\[).*\n?)*)", text, re.MULTILINE):
        if match.group("name") == name and f"type={kind}\n" in match.group("body"):
            return match.group("body")
    raise AssertionError(f"no [{name}] section of type {kind}")


def test_house_line_is_tls_with_srtp() -> None:
    pjsip: str = render(options(), CERT, KEY)["pjsip.conf"]
    assert "protocol=tls" in section(pjsip, "tls", "transport")
    endpoint: str = section(pjsip, "linphone", "endpoint")
    assert "transport=tls" in endpoint
    assert "media_encryption=sdes" in endpoint
    assert "use_avpf=yes" in endpoint
    assert "client_uri=sip:smithhouse@sip.linphone.org" in section(pjsip, "linphone-reg", "registration")


def test_satellites_never_on_5060_and_only_from_home() -> None:
    pjsip: str = render(options(), CERT, KEY)["pjsip.conf"]
    udp: str = section(pjsip, "udp", "transport")
    assert "bind=0.0.0.0:5062" in udp
    assert ":5060" not in pjsip
    endpoint: str = section(pjsip, "satellites", "endpoint")
    home: str = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
    line: str
    for line in ("deny=0.0.0.0/0.0.0.0", f"permit={home}", "contact_deny=0.0.0.0/0.0.0.0", f"contact_permit={home}"):
        assert line in endpoint
    assert "permit" not in section(pjsip, "satellites", "aor")


def test_semicolons_in_passwords_are_escaped() -> None:
    pjsip: str = render(options(house_password="a;b"), CERT, KEY)["pjsip.conf"]
    assert "password=a\\;b\n" in pjsip
    assert "password=a;b" not in pjsip


def test_satellites_dial_family_by_short_name() -> None:
    dialplan: str = render(options(), CERT, KEY)["extensions.conf"]
    assert "exten => dad,1,Dial(PJSIP/dad.smith@linphone,45)" in dialplan
    assert "exten => kid,1,Dial(PJSIP/kiddo@linphone,45)" in dialplan


def test_only_full_family_addresses_ring_the_satellites() -> None:
    dialplan: str = render(options(), CERT, KEY)["extensions.conf"]
    incoming: str = dialplan.split("[from-linphone]", 1)[1]
    checks: list[str] = re.findall(r'GotoIf\(\$\["\$\{CALLER\}" = "([^"]+)"\]\?family\)', incoming)
    assert checks == ["sip:dad.smith@sip.linphone.org", "sip:kiddo@sip.linphone.org"]
    # the refusal comes right after the checks, before the ringing
    assert incoming.index("Hangup(21)") < incoming.index("Dial(PJSIP/satellites")


def test_hang_up_handlers_never_dial() -> None:
    dialplan: str = render(options(), CERT, KEY)["extensions.conf"]
    handlers: list[str] = re.findall(r"^exten => h,.*$", dialplan, re.MULTILINE)
    assert handlers == ["exten => h,1,Hangup()", "exten => h,1,Hangup()"]


def test_no_family_refuses_everyone() -> None:
    dialplan: str = render(options(family=[]), CERT, KEY)["extensions.conf"]
    incoming: str = dialplan.split("[from-linphone]", 1)[1]
    assert "GotoIf" not in incoming
    assert "Hangup(21)" in incoming


def test_silent_calls_are_hung_up_on_both_legs() -> None:
    pjsip: str = render(options(), CERT, KEY)["pjsip.conf"]
    name: str
    for name in ("linphone", "satellites"):
        endpoint: str = section(pjsip, name, "endpoint")
        assert "rtp_timeout=20\n" in endpoint
        assert "rtp_timeout_hold=300\n" in endpoint


def test_debug_switch_controls_sip_logging() -> None:
    quiet: Options = options()
    assert "debug=no\n" in section(render(quiet, CERT, KEY)["pjsip.conf"], "global", "global")
    loud: Options = quiet.model_copy(update={"debug": True})
    assert "debug=yes\n" in section(render(loud, CERT, KEY)["pjsip.conf"], "global", "global")


def test_modules_needed_for_calls_are_never_skipped() -> None:
    modules: str = render(options(), CERT, KEY)["modules.conf"]
    needed: str
    for needed in ("chan_pjsip.so", "res_srtp.so", "app_dial.so", "res_pjsip.so", "codec_ulaw.so", "codec_alaw.so"):
        assert f"noload => {needed}" not in modules


def test_house_sign_in_renews_every_five_minutes() -> None:
    pjsip: str = render(options(), CERT, KEY)["pjsip.conf"]
    assert "expiration=300\n" in section(pjsip, "linphone-reg", "registration")
