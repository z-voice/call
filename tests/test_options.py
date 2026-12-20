"""The settings form: what is accepted, what is refused, and that errors never show secrets."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from zvoice_call.__main__ import explain
from zvoice_call.options import Options

SAT_PASSWORD: str = "correct-horse-battery"


def make(**changes: object) -> Options:
    data: dict[str, object] = {
        "house_account": "smithhouse",
        "house_password": "house-secret",
        "satellite_password": SAT_PASSWORD,
        "satellite_port": 5062,
        "family": [{"name": "Dad", "linphone": "dad.smith"}],
    }
    data.update(changes)
    return Options.model_validate_json(json.dumps(data))


def test_defaults_and_normalised_accounts() -> None:
    options: Options = make(
        house_account="  SmithHouse@sip.linphone.org ",
        family=[{"name": "Grandpa Joe", "linphone": "sip:Joe@sip.linphone.org"}],
    )
    assert options.house_account == "smithhouse"
    assert options.family[0].linphone == "joe"
    assert options.family[0].dial_name == "grandpajoe"
    assert options.family[0].address == "sip:joe@sip.linphone.org"


@pytest.mark.parametrize(
    "changes",
    [
        {"satellite_port": 5060},
        {"satellite_port": 80},
        {"satellite_port": "5062"},
        {"satellite_password": "short"},
        {"house_password": ""},
        {"house_password": "has\\backslash"},
        {"house_password": "new\nline"},
        {"house_password": " padded"},
        {"house_account": "dad@example.com"},
        {"house_account": "_pattern"},
        {"house_account": "dad.smith"},
        {"family": [{"name": "Dad", "linphone": "dad@example.com"}]},
        {"family": [{"name": "X", "linphone": "x1"}]},
        {"family": [{"name": "Dad", "linphone": "a1"}, {"name": "dad!", "linphone": "a2"}]},
        {"family": [{"name": "Dad", "linphone": "a1"}, {"name": "Mum", "linphone": "a1"}]},
        {"family": [{"name": "Dad", "linphone": "a1", "extra": "field"}]},
        {"unexpected": True},
    ],
)
def test_refused(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        make(**changes)


def test_errors_never_show_the_value() -> None:
    caught: pytest.ExceptionInfo[ValidationError]
    with pytest.raises(ValidationError) as caught:
        make(satellite_password="tiny-secret")
    message: str = explain(caught.value)
    assert "satellite_password" in message
    assert "tiny-secret" not in message
