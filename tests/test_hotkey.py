from unittest.mock import Mock

import pytest

from ui.quick_chat import QuickChatDialog


@pytest.mark.parametrize("shortcut", ["`", "~", "～", "·"])
def test_grave_key_dispatch_and_cleanup(shortcut, mocker):
    release = mocker.patch("ui.quick_chat.keyboard.on_release_key")
    hotkey = mocker.patch("ui.quick_chat.keyboard.add_hotkey")
    dialog = Mock(spec=QuickChatDialog, shortcut=None, hotkey=None)
    dialog.app = Mock()
    dialog.disable_hotkey.side_effect = lambda: QuickChatDialog.disable_hotkey(dialog)

    QuickChatDialog.set_hotkey(dialog, shortcut)
    QuickChatDialog.set_hotkey(dialog, shortcut)
    release.assert_called_once()
    code, callback = release.call_args.args
    assert code == 0x29
    callback(Mock())
    dialog.app.post_to_ui.assert_called_once_with(dialog.toggle_window)
    dialog.toggle_window.assert_not_called()

    QuickChatDialog.set_hotkey(dialog, "Alt")
    release.return_value.assert_called_once_with()
    hotkey.assert_called_once()
    dialog.disable_hotkey()
    hotkey.return_value.assert_called_once_with()
