from __future__ import annotations

from jarvis.tools import apps, notes, open_website, take_note, read_notes
from jarvis.tools.registry import get_tool


def test_open_app_uses_only_configured_command(monkeypatch):
    launched = []
    monkeypatch.setattr(apps.subprocess, "Popen", lambda command, **kwargs: launched.append((command, kwargs)))

    result = apps.open_app(
        "chrome",
        {"apps": {"Chrome": {"windows": ["chrome", "--new-window"]}}},
    )

    assert result == "Opening Chrome."
    assert launched == [(["chrome", "--new-window"], {"shell": False})]


def test_open_app_rejects_unlisted_name(monkeypatch):
    launched = []
    monkeypatch.setattr(apps.subprocess, "Popen", lambda *args, **kwargs: launched.append(args))

    result = apps.open_app("PowerShell", {"apps": {"Chrome": ["chrome"]}})

    assert "allowlist" in result
    assert not launched


def test_open_app_rejects_wrong_argument_type(monkeypatch):
    launched = []
    monkeypatch.setattr(apps.subprocess, "Popen", lambda *args, **kwargs: launched.append(args))

    result = get_tool("open_app").invoke(
        {"name": ["chrome"]}, {"apps": {"Chrome": ["chrome"]}}
    )

    assert "arguments were invalid" in result
    assert not launched


def test_open_website_rejects_non_http_scheme(monkeypatch):
    opened = []
    monkeypatch.setattr(open_website.webbrowser, "open", opened.append)

    result = open_website.open_website("javascript:alert(1)", {})

    assert result == "That website address doesn't look valid."
    assert not opened


def test_notes_are_saved_inside_selected_test_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(notes, "notes_path", lambda config: tmp_path / "notes.md")

    assert take_note.take_note("Remember the test", {}) == "I've saved that note."
    assert read_notes.read_notes({}) == "- Remember the test"
