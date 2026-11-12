# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Offline tests for analysis/studies/4_warehouse_checks/snowflake_preflight.py.

These exercise configuration handling and secret redaction only. They establish
nothing about authentication, role grants, object access, or query execution --
all of which require live credentials and remain unverified.

Runs under pytest, or standalone:  py -3.12 tests\\test_snowflake_preflight.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis" / "studies" / "4_warehouse_checks"))

import snowflake_preflight as sp  # noqa: E402

SENTINEL_PW = "S3ntinel-NotAReal-Password"
SENTINEL_PASSPHRASE = "S3ntinel-NotAReal-Passphrase"


def _clear_env() -> None:
    for name in list(os.environ):
        if name.startswith("SNOWFLAKE_"):
            del os.environ[name]


def test_scrub_redacts_password_from_error_text() -> None:
    _clear_env()
    os.environ["SNOWFLAKE_PASSWORD"] = SENTINEL_PW
    os.environ["SNOWFLAKE_PRIVATE_KEY_PASSPHRASE"] = SENTINEL_PASSPHRASE

    leaky = (
        f"250001 (08001): Failed to connect: user=X password={SENTINEL_PW} "
        f"passphrase={SENTINEL_PASSPHRASE}"
    )
    scrubbed = sp._scrub(leaky)

    assert SENTINEL_PW not in scrubbed
    assert SENTINEL_PASSPHRASE not in scrubbed
    assert "redacted" in scrubbed
    _clear_env()


def test_scrub_leaves_ordinary_text_alone() -> None:
    _clear_env()
    msg = "Connection failed (OperationalError): could not resolve host"
    assert sp._scrub(msg) == msg


def test_no_auth_method_is_an_actionable_error() -> None:
    _clear_env()
    os.environ["SNOWFLAKE_ACCOUNT"] = "acct.region"
    os.environ["SNOWFLAKE_USER"] = "someone"
    try:
        sp.build_connect_kwargs()
    except sp.PreflightError as exc:
        assert "SNOWFLAKE_PRIVATE_KEY_PATH" in str(exc)
        assert "SNOWFLAKE_PASSWORD" in str(exc)
    else:
        raise AssertionError("expected PreflightError when no auth method is configured")
    _clear_env()


def test_both_auth_methods_is_rejected() -> None:
    """Ambiguity about which credential is in use must fail loudly, not pick one."""
    _clear_env()
    os.environ.update(
        {
            "SNOWFLAKE_ACCOUNT": "acct.region",
            "SNOWFLAKE_USER": "someone",
            "SNOWFLAKE_PASSWORD": SENTINEL_PW,
            "SNOWFLAKE_PRIVATE_KEY_PATH": "~/nonexistent.p8",
        }
    )
    try:
        sp.build_connect_kwargs()
    except sp.PreflightError as exc:
        assert SENTINEL_PW not in str(exc)
    else:
        raise AssertionError("expected PreflightError when both auth methods are set")
    _clear_env()


def test_missing_key_file_names_the_path() -> None:
    _clear_env()
    os.environ.update(
        {
            "SNOWFLAKE_ACCOUNT": "acct.region",
            "SNOWFLAKE_USER": "someone",
            "SNOWFLAKE_PRIVATE_KEY_PATH": "~/definitely/not/here.p8",
        }
    )
    try:
        sp.build_connect_kwargs()
    except sp.PreflightError as exc:
        assert "does not exist on this machine" in str(exc)
    except ImportError:  # cryptography absent; the check is then untestable here
        pass
    _clear_env()


def test_missing_required_env_is_named() -> None:
    _clear_env()
    try:
        sp.build_connect_kwargs()
    except sp.PreflightError as exc:
        assert "SNOWFLAKE_ACCOUNT" in str(exc)
    else:
        raise AssertionError("expected PreflightError with no configuration at all")


def test_connection_profile_absent_is_reported_clearly() -> None:
    _clear_env()
    toml_path = Path.home() / ".snowflake" / "connections.toml"
    if toml_path.is_file():
        return  # a real profile exists on this machine; nothing to assert
    try:
        sp.build_connect_kwargs("prozorro")
    except sp.PreflightError as exc:
        assert "connections.toml" in str(exc)
    else:
        raise AssertionError("expected PreflightError for a missing profile file")


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as exc:  # noqa: BLE001 - standalone runner
                failures += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{'ALL PASSED' if not failures else f'{failures} FAILED'}")
    raise SystemExit(1 if failures else 0)
