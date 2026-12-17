from unittest.mock import Mock

import main
import pytest
from core import platform


def test_is_elevated_reports_shell_answer(monkeypatch):
    shell32 = Mock()
    shell32.IsUserAnAdmin.return_value = 1
    monkeypatch.setattr(platform.ctypes, "windll", Mock(shell32=shell32), raising=False)

    assert platform.is_elevated() is True
    shell32.IsUserAnAdmin.assert_called_once_with()


def test_relaunch_as_admin_uses_runas_verb(monkeypatch):
    shell32 = Mock()
    shell32.ShellExecuteW.return_value = 42
    monkeypatch.setattr(platform.ctypes, "windll", Mock(shell32=shell32), raising=False)
    monkeypatch.setattr(platform.sys, "executable", r"C:\Python311\python.exe")
    monkeypatch.setattr(platform.sys, "argv", [r"C:\app\main.py", "--debug"])
    monkeypatch.setattr(platform.os, "getcwd", lambda: r"C:\app")

    assert platform.relaunch_as_admin() is True
    verb, executable, parameters = shell32.ShellExecuteW.call_args.args[1:4]
    assert verb == "runas"
    assert executable == r"C:\Python311\python.exe"
    assert "main.py" in parameters
    assert "--debug" in parameters


@pytest.mark.parametrize("result", [0, 5, None])
def test_relaunch_as_admin_reports_declined_uac(monkeypatch, result):
    shell32 = Mock()
    shell32.ShellExecuteW.return_value = result
    monkeypatch.setattr(platform.ctypes, "windll", Mock(shell32=shell32), raising=False)

    assert platform.relaunch_as_admin() is False


def test_ensure_admin_continues_when_already_elevated(monkeypatch):
    relaunch = Mock()
    monkeypatch.setattr(main, "is_elevated", lambda: True)
    monkeypatch.setattr(main, "relaunch_as_admin", relaunch)

    assert main.ensure_admin() is True
    relaunch.assert_not_called()


def test_ensure_admin_stops_after_elevated_restart(monkeypatch):
    user32 = Mock()
    monkeypatch.setattr(main, "is_elevated", lambda: False)
    monkeypatch.setattr(main, "relaunch_as_admin", lambda: True)
    monkeypatch.setattr(main.ctypes, "windll", Mock(user32=user32), raising=False)

    assert main.ensure_admin() is False
    user32.MessageBoxW.assert_not_called()


def test_ensure_admin_warns_when_uac_declined(monkeypatch):
    user32 = Mock()
    monkeypatch.setattr(main, "is_elevated", lambda: False)
    monkeypatch.setattr(main, "relaunch_as_admin", lambda: False)
    monkeypatch.setattr(main.ctypes, "windll", Mock(user32=user32), raising=False)

    assert main.ensure_admin() is False
    user32.MessageBoxW.assert_called_once()
