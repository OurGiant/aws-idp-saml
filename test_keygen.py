# coding=utf-8
"""Tests for the passphrase handling in keygen.py, run as a script against a temporary home."""

import runpy
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.serialization import load_pem_private_key

KEYGEN = str(Path(__file__).with_name("keygen.py"))


@pytest.fixture
def run_keygen(monkeypatch, tmp_path):
    def run(passphrases, confirmations=()):
        passphrases, confirmations = iter(passphrases), iter(confirmations)
        monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
        monkeypatch.setattr("getpass.getpass", lambda prompt="": next(passphrases))
        monkeypatch.setattr("builtins.input", lambda prompt="": next(confirmations))
        monkeypatch.setattr("signal.signal", lambda *args: None)
        runpy.run_path(KEYGEN)
        assert next(passphrases, None) is None, "not every passphrase prompt was shown"
        assert next(confirmations, None) is None, "not every confirmation was shown"
        return (tmp_path / ".aws" / "private_key.pem").read_bytes()

    return run


def test_matching_passphrase_encrypts_the_key(run_keygen, capsys):
    pem = run_keygen(["secret", "secret"])

    load_pem_private_key(pem, password=b"secret")
    assert "(encrypted, 0600 permissions)" in capsys.readouterr().out


def test_mismatched_passphrases_are_asked_for_again(run_keygen, capsys):
    pem = run_keygen(["secret", "typo", "secret", "secret"])

    load_pem_private_key(pem, password=b"secret")
    assert "don't match" in capsys.readouterr().out


@pytest.mark.parametrize("first, second", [("secret", ""), ("", "secret")])
def test_one_blank_entry_never_saves_an_unencrypted_key(run_keygen, first, second):
    pem = run_keygen([first, second, "secret", "secret"])

    load_pem_private_key(pem, password=b"secret")


def test_blank_passphrase_is_saved_unencrypted_only_when_confirmed(run_keygen, capsys):
    pem = run_keygen(["", ""], ["y"])

    load_pem_private_key(pem, password=None)
    output = capsys.readouterr().out
    assert "(NOT encrypted, 0600 permissions)" in output
    assert "(encrypted" not in output


def test_declining_an_unencrypted_key_asks_again(run_keygen):
    pem = run_keygen(["", "", "secret", "secret"], [""])

    load_pem_private_key(pem, password=b"secret")
