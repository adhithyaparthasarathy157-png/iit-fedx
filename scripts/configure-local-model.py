"""Configure a loopback OpenAI-compatible model without exposing input."""

from __future__ import annotations

import getpass
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

PREFIX = "INCIDENT_INTELLIGENCE_"
MANAGED = {
    "MODEL_PROVIDER",
    "MODEL_IDENTIFIER",
    "MODEL_BASE_URL",
    "MODEL_API_KEY",
    "REASONING_MODE",
}
DEFAULT_URL = "http://127.0.0.1:11434/v1"


def _restrict_windows_acl(path: Path) -> None:
    if os.name != "nt":
        os.chmod(path, 0o600)
        return
    import subprocess

    account = subprocess.check_output(["whoami"], text=True, stderr=subprocess.DEVNULL).strip()
    if not account:
        raise OSError("Current Windows account could not be identified")
    subprocess.run(
        ["icacls", str(path), "/inheritance:r", "/grant:r", account + ":(F)"],
        check=True,
        capture_output=True,
        text=True,
    )


def configure(path: Path, ask=input, secret=getpass.getpass) -> None:
    print("Loopback model setup. The address is restricted to this computer.")
    model = ask("Installed model identifier: ").strip()
    if not model or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,256}", model):
        raise ValueError("Enter a valid installed model identifier.")
    key = secret("Local server key (hidden, leave blank if unused): ")
    if any(character in key for character in "\r\n"):
        raise ValueError("The key must be one line.")
    parsed = urlsplit(DEFAULT_URL)
    if parsed.hostname not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("Only a loopback endpoint is supported.")

    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    retained = []
    for line in existing.splitlines():
        match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if not match or match.group(1) not in {PREFIX + name for name in MANAGED}:
            retained.append(line)
    values = [
        ("MODEL_PROVIDER", "openai_compatible"),
        ("MODEL_IDENTIFIER", model),
        ("MODEL_BASE_URL", DEFAULT_URL),
        ("MODEL_API_KEY", key),
        ("REASONING_MODE", "offline_deterministic"),
    ]
    content = "\n".join(retained).rstrip()
    content += (
        ("\n\n" if content else "")
        + "\n".join(f"{PREFIX}{name}={value}" for name, value in values)
        + "\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    _restrict_windows_acl(path)
    print("Loopback model settings saved. Credential value was not displayed.")
    print("AI-assisted mode remains opt-in in the NEXUS interface.")


if __name__ == "__main__":
    try:
        configure(Path(__file__).resolve().parents[1] / ".env")
    except (OSError, ValueError, EOFError) as error:
        print(
            f"Setup failed: {type(error).__name__}. No credential value was shown.", file=sys.stderr
        )
        raise SystemExit(1) from None
