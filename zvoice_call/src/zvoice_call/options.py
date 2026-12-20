"""The app's settings, as Home Assistant writes them to /data/options.json.

Every value here ends up inside Asterisk's configuration, so each one is checked
before anything is written: names and accounts are reduced to safe characters, and
passwords may not contain anything that would end or break a configuration line.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, ClassVar, Self, TypeAlias

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

LINPHONE_DOMAIN: str = "sip.linphone.org"

# The Echo kernel's built-in SIP helper drops the plugin's call invites on 5060.
FORBIDDEN_SATELLITE_PORT: int = 5060

# A Linphone user name, as the account form allows it.
_SIP_USER: re.Pattern[str] = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")

# Asterisk's own single-letter extensions (h, i, s, t, ...) must never collide with a
# family member's short name, so short names have at least two characters.
_DIAL_NAME: re.Pattern[str] = re.compile(r"[a-z0-9]{2,32}")


def linphone_user(value: str) -> str:
    """Reduce 'Dad@sip.linphone.org', 'sip:dad@sip.linphone.org' or 'dad' to 'dad'."""
    address: str = value.strip().lower().removeprefix("sip:")
    parts: tuple[str, str, str] = address.partition("@")
    user: str = parts[0]
    domain: str = parts[2]
    if parts[1]:
        if domain != LINPHONE_DOMAIN:
            raise ValueError(f"only {LINPHONE_DOMAIN} accounts are supported, not {domain}")
    if not _SIP_USER.fullmatch(user):
        raise ValueError("a Linphone user name: letters, digits and . _ - only, starting with a letter or digit")
    return user


def dial_name(value: str) -> str:
    """The short name said or dialled for a family member: 'Grandpa Joe' becomes 'grandpajoe'."""
    name: str = re.sub(r"[^a-z0-9]", "", value.lower())
    if not _DIAL_NAME.fullmatch(name):
        raise ValueError("a name with at least two letters or digits")
    return name


def secret(value: str) -> str:
    """A password Asterisk can hold: printable, no backslash, no surrounding spaces."""
    if not value:
        raise ValueError("must not be empty")
    if len(value) > 128:
        raise ValueError("at most 128 characters")
    if value != value.strip():
        raise ValueError("must not start or end with a space")
    if any(not char.isprintable() for char in value):
        raise ValueError("printable characters only")
    if "\\" in value:
        raise ValueError("must not contain a backslash")
    return value


LinphoneUser: TypeAlias = Annotated[str, AfterValidator(linphone_user)]
Secret: TypeAlias = Annotated[str, AfterValidator(secret)]


class FamilyMember(BaseModel):
    """One person the satellites can call, and who may call the house."""

    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, frozen=True, extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=64)]
    linphone: LinphoneUser

    @property
    def dial_name(self) -> str:
        return dial_name(self.name)

    @property
    def address(self) -> str:
        """The caller address Linphone's server vouches for, as Asterisk compares it."""
        return f"sip:{self.linphone}@{LINPHONE_DOMAIN}"

    @model_validator(mode="after")
    def _name_is_dialable(self) -> Self:
        dial_name(self.name)
        return self


class Options(BaseModel):
    """Everything the settings form asks for."""

    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, frozen=True, extra="forbid")

    house_account: LinphoneUser
    house_password: Secret
    satellite_password: Annotated[Secret, Field(min_length=12)]
    satellite_port: Annotated[int, Field(ge=1024, le=65535)] = 5062
    family: list[FamilyMember] = []
    debug: bool = False

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.satellite_port == FORBIDDEN_SATELLITE_PORT:
            raise ValueError("satellite_port must not be 5060: the Echo's kernel drops calls on that port")
        names: list[str] = [member.dial_name for member in self.family]
        if len(names) != len(set(names)):
            raise ValueError("two family members have the same name")
        accounts: list[str] = [member.linphone for member in self.family]
        if len(accounts) != len(set(accounts)):
            raise ValueError("two family members have the same Linphone account")
        if self.house_account in accounts:
            raise ValueError("the house account cannot also be a family member's account")
        return self


def load(path: Path) -> Options:
    return Options.model_validate_json(path.read_text(encoding="utf-8"))
