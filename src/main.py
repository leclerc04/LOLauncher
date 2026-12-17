import ctypes
import sys
import tkinter as tk

from core.config import ensure_config_dir, read_json
from core.constants import CONFIG_FILENAME, GUI_CONFIG_FILENAME
from core.platform import instance_event, is_elevated, relaunch_as_admin
from ui.app import App
from ui.dialogs import TkDialogService


def main() -> int:
    if not ensure_admin():
        return 1
    with instance_event() as show_requested:
        if show_requested is None:
            return 0
        return run_app(show_requested)


def ensure_admin() -> bool:
    """一键喊话要往游戏进程注入按键，而游戏通常以管理员权限运行，因此必须提权。

    返回 True 表示当前进程已具备权限、可以继续运行；返回 False 表示应退出
    （要么已经以管理员身份重新启动，要么用户拒绝了提权）。
    """
    if is_elevated():
        return True
    if relaunch_as_admin():
        return False
    ctypes.windll.user32.MessageBoxW(
        None,
        "一键喊话需要管理员权限才能把按键发送到游戏窗口。\n"
        "游戏以管理员身份运行时，普通权限的 LOLauncher 发送的按键会被 Windows 直接丢弃。\n\n"
        "请重新启动 LOLauncher，并在弹窗中选择“是”。",
        "LOLauncher",
        0x00000010,  # MB_ICONERROR
    )
    return False


def run_app(show_requested) -> int:
    ensure_config_dir()
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.withdraw()
    try:
        dialog = TkDialogService(root)
        config = read_json(CONFIG_FILENAME)
        ui_config = read_json(GUI_CONFIG_FILENAME)
        app = App(config, ui_config, root=root, dialog=dialog)

        def check_show_request():
            if show_requested():
                app.request_show()
            root.after(200, check_show_request)

        check_show_request()
        return app.run()
    finally:
        root.destroy()


if __name__ == "__main__":
    sys.exit(main())
