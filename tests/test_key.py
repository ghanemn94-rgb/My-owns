"""مفتاح الماك. الأمر security مزيف هنا، وما فيه اتصال حقيقي."""

import subprocess
from types import SimpleNamespace as NS

import pytest

from padel.coach import claude, key

GOOD = "sk-ant-api03-" + "a" * 40


@pytest.fixture
def chain(monkeypatch):
    box, seen = {}, []

    def run(cmd, input="", **kw):
        seen.append(cmd)
        if cmd[1] == "-i":
            box["k"] = input.split(" -w ")[1].strip()
        if cmd[1].startswith("delete"):
            return NS(returncode=0 if box.pop("k", None) else 44, stdout="")
        return NS(returncode=0 if "k" in box else 44, stdout=box.get("k", "") + "\n")

    monkeypatch.setattr(key, "mac", lambda: True)
    monkeypatch.setattr(subprocess, "run", run)
    return seen


def test_saved_without_showing_in_the_command(chain):
    assert key.load() == "" and key.save(GOOD) and key.load() == GOOD
    assert not any(GOOD in w for c in chain for w in c)
    assert key.forget() and key.load() == ""


@pytest.mark.parametrize("bad", ["", "hello", GOOD + "\ndelete-keychain", GOOD + " x", "sk-ant-admin01-" + "a" * 40])
def test_wrong_text_is_refused(chain, bad):
    with pytest.raises(ValueError):
        key.save(bad)
    assert not chain


def test_client_uses_it(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert not claude.available()
    monkeypatch.setattr(claude, "KEY", GOOD)
    assert claude.available() and claude.Claude(claude.Budget(1)).client.api_key == GOOD
