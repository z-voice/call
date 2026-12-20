"""Start the app: check the settings, write Asterisk's configuration, then run Asterisk."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from .options import Options, load
from .render import render

OPTIONS_PATH: Path = Path(os.environ.get("ZVOICE_OPTIONS", "/data/options.json"))
ASTERISK_DIR: Path = Path(os.environ.get("ZVOICE_ASTERISK_DIR", "/etc/asterisk"))
TLS_DIR: Path = Path(os.environ.get("ZVOICE_TLS_DIR", "/data/tls"))


def explain(error: ValidationError) -> str:
    """The settings' problems, by field, without the values: they may be passwords."""
    lines: list[str] = []
    problem: ErrorDetails
    for problem in error.errors(include_input=False, include_url=False):
        field: str = ".".join(str(part) for part in problem["loc"]) or "settings"
        lines.append(f"  {field}: {problem['msg']}")
    return "\n".join(lines)


def ensure_certificate(directory: Path) -> tuple[Path, Path]:
    """A self-signed certificate for Asterisk's TLS client side, made once and kept."""
    cert: Path = directory / "house.crt"
    key: Path = directory / "house.key"
    if not (cert.exists() and key.exists()):
        directory.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
             "-subj", "/CN=z-voice-call", "-keyout", str(key), "-out", str(cert)],
            check=True,
            capture_output=True,
        )
        key.chmod(0o600)
    return cert, key


def write_config(files: dict[str, str], directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    name: str
    content: str
    for name, content in files.items():
        path: Path = directory / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o600)


def main() -> int:
    try:
        options: Options = load(OPTIONS_PATH)
    except ValidationError as error:
        print(f"z-voice Call: the settings need fixing:\n{explain(error)}", file=sys.stderr)
        return 1
    cert: Path
    key: Path
    cert, key = ensure_certificate(TLS_DIR)
    write_config(render(options, cert, key), ASTERISK_DIR)
    names: str = ", ".join(member.dial_name for member in options.family) or "nobody yet"
    print(f"z-voice Call: house line {options.house_account}, satellites on UDP {options.satellite_port}, family: {names}")
    sys.stdout.flush()
    os.execvp("asterisk", ["asterisk", "-f", "-vv"])


if __name__ == "__main__":
    sys.exit(main())
