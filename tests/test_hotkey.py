from unittest.mock import Mock

import pytest

from ui.quick_chat import QuickChatDialog


def make_dialog(mocker):
    hook = mocker.patch("ui.quick_chat.keyboard.hook_key")
    hotkey = mocker.patch("ui.quick_chat.keyboard.add_hotkey")
    dialog = Mock(spec=QuickChatDialog, shortcut=None, hotkey=None, grave_pressed=False)
    dialog.app = Mock()
    dialog.disable_hotkey.side_effect = lambda: QuickChatDialog.disable_hotkey(dialog)
    dialog.on_grave_key = lambda event: QuickChatDialog.on_grave_key(dialog, event)
    return dialog, hook, hotkey


@pytest.mark.parametrize("shortcut", ["`", "~", "～", "·"])
def test_grave_key_toggles_once_per_press(shortcut, mocker):
    dialog, hook, hotkey = make_dialog(mocker)

    QuickChatDialog.set_hotkey(dialog, shortcut)
    QuickChatDialog.set_hotkey(dialog, shortcut)
    hook.assert_called_once()
    code, callback = hook.call_args.args
    assert code == 0x29

    callback(Mock(event_type="down"))
    dialog.app.post_to_ui.assert_called_once_with(dialog.toggle_window)

    # 按住不放产生的自动重复不应再次切换
    callback(Mock(event_type="down"))
    dialog.app.post_to_ui.assert_called_once_with(dialog.toggle_window)

    # 松开按键不改变面板，再按一次才会再次切换
    callback(Mock(event_type="up"))
    callback(Mock(event_type="down"))
    assert dialog.app.post_to_ui.call_count == 2

    QuickChatDialog.set_hotkey(dialog, "Alt")
    hook.return_value.assert_called_once_with()
    hotkey.assert_called_once()
    dialog.disable_hotkey()
    hotkey.return_value.assert_called_once_with()


def test_disable_hotkey_resets_grave_latch(mocker):
    dialog, hook, hotkey = make_dialog(mocker)

    QuickChatDialog.set_hotkey(dialog, "`")
    callback = hook.call_args.args[1]
    callback(Mock(event_type="down"))
    assert dialog.grave_pressed is True

    QuickChatDialog.disable_hotkey(dialog)

    assert dialog.grave_pressed is False
