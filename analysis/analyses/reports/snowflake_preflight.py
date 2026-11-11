# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Snowflake connection preflight.

Answers one question and nothing else: *can this machine authenticate, and as whom?*
It runs a single metadata query, prints session identity plus the query ID and duration,
and exits non-zero with an actionable message on failure.

No credential value is ever printed, logged, or returned. Configuration comes from
environment variables or ``~/.snowflake/connections.toml`` only -- never from a literal
in this file, a notebook cell, or a committed config.

Required environment variables
------------------------------
    SNOWFLAKE_ACCOUNT     e.g. xdc20991.us-east-1
    SNOWFLAKE_USER
    SNOWFLAKE_ROLE
    SNOWFLAKE_WAREHOUSE
    SNOWFLAKE_DATABASE
    SNOWFLAKE_SCHEMA      optional; defaults to DETECTION

Exactly one authentication method:
    SNOWFLAKE_PASSWORD            password auth, or
    SNOWFLAKE_PRIVATE_KEY_PATH    path to a PKCS#8 .p8 file (preferred for non-interactive use)
    SNOWFLAKE_PRIVATE_KEY_PASSPHRASE   optional, only if the key is encrypted

PowerShell, current session only (does not persist, does not reach the repo):

    $env:SNOWFLAKE_ACCOUNT   = "xdc20991.us-east-1"
    $env:SNOWFLAKE_USER      = "<user>"
    $env:SNOWFLAKE_PASSWORD  = Read-Host "Snowflake password" -AsSecureString | `
        ForEach-Object { [Runtime.InteropServices.Marshal]::PtrToStringAuto(
            [Runtime.InteropServices.Marshal]::SecureStringToBSTR($_)) }
    $env:SNOWFLAKE_ROLE      = "PROZORRO_RW_ROLE"
    $env:SNOWFLAKE_WAREHOUSE = "COMPUTE_WH"
    $env:SNOWFLAKE_DATABASE  = "PROZORRO"
    $env:SNOWFLAKE_SCHEMA    = "DETECTION"

Alternative: a profile in ``~/.snowflake/connections.toml``. Preferred when a tool has to
reconnect from separate processes, because environment variables do not survive between
them. The connector reads the file directly; no secret enters this process's environment.

    [prozorro]
    account   = "..."
    user      = "..."
    password  = "..."
    role      = "PROZORRO_RW_ROLE"
    warehouse = "COMPUTE_WH"
    database  = "PROZORRO"
    schema    = "DETECTION"

Usage:
    py -3.12 tools\\snowflake_preflight.py
    py -3.12 tools\\snowflake_preflight.py --statement-timeout 30
    py -3.12 tools\\snowflake_preflight.py --connection prozorro
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

# Query text is fixed and contains no user input, so there is nothing to bind here.
# Every later query in this project uses explicit column lists and bound parameters.
_IDENTITY_SQL = """
SELECT CURRENT_ACCOUNT()   AS account,
       CURRENT_USER()      AS user_name,
       CURRENT_ROLE()      AS role_name,
       CURRENT_WAREHOUSE() AS warehouse,
       CURRENT_DATABASE()  AS database_name,
       CURRENT_SCHEMA()    AS schema_name,
       CURRENT_REGION()    AS region,
       CURRENT_VERSION()   AS server_version
""".strip()

_REQUIRED = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER")


class PreflightError(RuntimeError):
    """Raised with a message the user can act on directly."""


def _scrub(text: str) -> str:
    """Redact any secret this process holds from text about to be shown.

    Third-party exception messages are not audited for secret content, so do not
    assume they are clean -- scrub instead. Every path that prints or raises text
    derived from an underlying error passes through here.

    Covers only secrets sourced from the environment. With a ``connections.toml``
    profile the connector holds the credential and it never enters this process, so
    there is nothing here to redact.
    """
    for name in ("SNOWFLAKE_PASSWORD", "SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"):
        value = os.environ.get(name)
        if value and value in text:
            text = text.replace(value, f"<{name} redacted>")
    return text


def _load_private_key(path_str: str) -> bytes:
    """Return DER-encoded PKCS#8 bytes for key-pair auth.

    A path someone mentioned in a chat handoff is not an installed key, so the
    existence check is explicit and fails loudly.
    """
    try:
        from cryptography.hazmat.primitives.serialization import (
            Encoding,
            NoEncryption,
            PrivateFormat,
            load_pem_private_key,
        )
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise PreflightError(
            "Key-pair auth needs the 'cryptography' package: py -3.12 -m pip install cryptography"
        ) from exc

    key_path = Path(os.path.expanduser(path_str))
    if not key_path.is_file():
        raise PreflightError(
            f"SNOWFLAKE_PRIVATE_KEY_PATH points at {key_path}, which does not exist on this "
            "machine. Either install the key file there or use password auth instead."
        )

    passphrase = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
    try:
        key = load_pem_private_key(
            key_path.read_bytes(),
            password=passphrase.encode() if passphrase else None,
        )
    except (ValueError, TypeError) as exc:
        raise PreflightError(
            f"Could not load the private key at {key_path}. If it is passphrase-protected, set "
            "SNOWFLAKE_PRIVATE_KEY_PASSPHRASE. Underlying error type: "
            f"{type(exc).__name__}"
        ) from exc

    return key.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption())


def build_connect_kwargs(connection_name: str | None = None) -> dict[str, Any]:
    """Assemble connection parameters.

    With ``connection_name``, defer entirely to the named profile in
    ``~/.snowflake/connections.toml``; the connector reads the file itself and no secret
    passes through this process's environment. Otherwise read environment variables.

    The returned dict carries secret material. Never log it, never repr it, never
    include it in an exception message.
    """
    if connection_name:
        toml_path = Path.home() / ".snowflake" / "connections.toml"
        if not toml_path.is_file():
            raise PreflightError(
                f"Connection profile '{connection_name}' requested but {toml_path} does not exist. "
                "Create it with a [profile] section, or use environment variables instead."
            )
        return {"connection_name": connection_name}

    missing = [name for name in _REQUIRED if not os.environ.get(name)]
    if missing:
        raise PreflightError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". See the module docstring for the PowerShell block that sets them."
        )

    kwargs: dict[str, Any] = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "client_session_keep_alive": False,
        # Identifies this client in Snowflake's query history; contains no secret.
        "application": "prozorro_preflight",
    }
    for env_name, kwarg in (
        ("SNOWFLAKE_ROLE", "role"),
        ("SNOWFLAKE_WAREHOUSE", "warehouse"),
        ("SNOWFLAKE_DATABASE", "database"),
        ("SNOWFLAKE_SCHEMA", "schema"),
    ):
        value = os.environ.get(env_name)
        if value:
            kwargs[kwarg] = value

    key_path = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH")
    password = os.environ.get("SNOWFLAKE_PASSWORD")
    if key_path and password:
        raise PreflightError(
            "Both SNOWFLAKE_PRIVATE_KEY_PATH and SNOWFLAKE_PASSWORD are set. Unset one so the "
            "authentication method in use is unambiguous."
        )
    if key_path:
        kwargs["private_key"] = _load_private_key(key_path)
    elif password:
        kwargs["password"] = password
    else:
        raise PreflightError(
            "No authentication method configured. Set SNOWFLAKE_PRIVATE_KEY_PATH (preferred) or "
            "SNOWFLAKE_PASSWORD."
        )
    return kwargs


def run_preflight(
    statement_timeout_s: int = 30, connection_name: str | None = None
) -> dict[str, Any]:
    """Connect, run the identity query, and return the session facts.

    Returns a dict of CURRENT_* values plus query_id and duration_s. Raises
    PreflightError with remediation text on any failure.
    """
    try:
        import snowflake.connector  # noqa: PLC0415 - imported late so --help works without it
    except ImportError as exc:
        raise PreflightError(
            "snowflake-connector-python is not installed in this interpreter. Install it with: "
            "py -3.12 -m pip install snowflake-connector-python"
        ) from exc

    kwargs = build_connect_kwargs(connection_name)
    kwargs["login_timeout"] = 30
    kwargs["network_timeout"] = 60

    started = time.perf_counter()
    try:
        conn = snowflake.connector.connect(**kwargs)
    except Exception as exc:  # connector raises several distinct error classes
        raise PreflightError(
            _scrub(f"Connection failed ({type(exc).__name__}): {exc}")
            + "\nCheck, in order: account identifier spelling, whether the credential has been "
            "rotated, whether the role exists and is granted to this user, and network egress."
        ) from exc

    try:
        with conn.cursor() as cur:
            cur.execute(f"ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = {int(statement_timeout_s)}")
            cur.execute(_IDENTITY_SQL)
            row = cur.fetchone()
            columns = [c[0].lower() for c in cur.description]
            query_id = cur.sfqid
    finally:
        conn.close()

    facts = dict(zip(columns, row))
    facts["query_id"] = query_id
    facts["duration_s"] = round(time.perf_counter() - started, 3)
    return facts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--statement-timeout",
        type=int,
        default=30,
        help="Session statement timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--connection",
        default=os.environ.get("SNOWFLAKE_CONNECTION_NAME"),
        help=(
            "Profile name in ~/.snowflake/connections.toml. Preferred over environment "
            "variables when a tool must reconnect across separate processes."
        ),
    )
    args = parser.parse_args(argv)

    try:
        facts = run_preflight(args.statement_timeout, args.connection)
    except PreflightError as exc:
        print(f"PREFLIGHT FAILED\n{_scrub(str(exc))}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - last line of defence against an unscrubbed traceback
        print(
            f"PREFLIGHT FAILED (unhandled {type(exc).__name__})\n{_scrub(str(exc))}",
            file=sys.stderr,
        )
        return 2

    print("PREFLIGHT OK")
    for key in (
        "account",
        "user_name",
        "role_name",
        "warehouse",
        "database_name",
        "schema_name",
        "region",
        "server_version",
        "query_id",
        "duration_s",
    ):
        print(f"  {key:<15} {facts.get(key)}")
    print(
        "\nEvidence status of these values: reproduced (this session, this machine).\n"
        "Nothing about table contents, row counts, or schemas is established by this check."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
