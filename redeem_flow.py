"""Drive the in-game redeem dialog, checking which screen is showing before every click.

The game closes the dialog by itself when a code is accepted and leaves it open when
the code is used or invalid, so "did the dialog close" is the redeem result.

On the settings page the dialog's buttons sit on top of the account lock switches, so
a click on the wrong screen can change account settings. Anything unrecognised aborts.
"""

import ctypes
from enum import Enum
import time

import pyautogui
import pyperclip

# Points are fractions of the screen size, so any 16:9 resolution works.
ANCHOR_POINT = (0.3000, 0.2427)  # page background, above the redeem dialog
GUARD_POINT = (0.2500, 0.6551)  # same row as the dialog buttons
CANCEL_POINT = (0.4615, 0.6551)

# Brightness (anchor, guard) measured at 1920x1080:
#   settings page 202, 178~197 / redeem dialog 57, 36 / set-password dialog 36, 38
SETTINGS_MIN = 120
DIALOG_ANCHOR_RANGE = (47, 100)
DIALOG_GUARD_MAX = 60

SCREEN_TIMEOUT = 3.0
POLL_SECONDS = 0.15


class Screen(Enum):
    SETTINGS = "設定頁"
    REDEEM_DIALOG = "兌換彈窗"
    UNKNOWN = "無法辨識的畫面"


class UnsafeState(Exception):
    pass


def is_admin():
    """Windows silently drops input sent to a game running with higher privileges."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return True  # cannot tell, so do not nag


def classify(anchor, guard):
    if anchor >= SETTINGS_MIN and guard >= SETTINGS_MIN:
        return Screen.SETTINGS
    low, high = DIALOG_ANCHOR_RANGE
    if low <= anchor <= high and guard <= DIALOG_GUARD_MAX:
        return Screen.REDEEM_DIALOG
    return Screen.UNKNOWN


def to_pixels(point):
    width, height = pyautogui.size()
    return int(point[0] * width), int(point[1] * height)


def brightness(point):
    r, g, b = pyautogui.pixel(*to_pixels(point))[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def current_screen():
    try:
        return classify(brightness(ANCHOR_POINT), brightness(GUARD_POINT))
    except OSError:  # exclusive fullscreen cannot be read
        return Screen.UNKNOWN


def wait_for(screen, timeout):
    """Two matches in a row are required, so a fade animation is not mistaken for a screen."""
    deadline = time.monotonic() + timeout
    hits = 0
    while time.monotonic() < deadline:
        hits = hits + 1 if current_screen() is screen else 0
        if hits >= 2:
            return True
        time.sleep(POLL_SECONDS)
    return False


def click_on(screen, x, y):
    actual = current_screen()
    if actual is not screen:
        raise UnsafeState(f"預期在{screen.value}，實際是{actual.value}，為避免誤點已停止。")
    pyautogui.click(x, y)


def ctrl_key(key):
    pyautogui.keyDown("ctrl")
    try:
        time.sleep(0.08)
        pyautogui.press(key)
        time.sleep(0.08)
    finally:
        pyautogui.keyUp("ctrl")


def ensure_settings_page():
    if not wait_for(Screen.SETTINGS, SCREEN_TIMEOUT):
        raise UnsafeState("請讓遊戲停在【設定 → 其他】頁、關閉彈窗，並使用視窗或無邊框模式。")


def submit_code(code, entry_pos, input_pos, confirm_pos, result_timeout):
    """Return True if the game accepted the code, False if it is used or invalid."""
    ensure_settings_page()
    click_on(Screen.SETTINGS, *entry_pos)
    if not wait_for(Screen.REDEEM_DIALOG, SCREEN_TIMEOUT):
        raise UnsafeState("兌換彈窗沒有打開，請重新校準位置。")

    pyperclip.copy(code)
    for _ in range(2):
        click_on(Screen.REDEEM_DIALOG, *input_pos)
        time.sleep(0.15)
    ctrl_key("a")
    pyautogui.press("backspace")
    time.sleep(0.08)
    ctrl_key("v")
    time.sleep(0.2)
    click_on(Screen.REDEEM_DIALOG, *confirm_pos)

    if wait_for(Screen.SETTINGS, result_timeout):
        return True
    actual = current_screen()
    if actual is not Screen.REDEEM_DIALOG:
        raise UnsafeState(f"送出後出現{actual.value}，無法判斷結果，已停止。")
    return False


def close_dialog():
    click_on(Screen.REDEEM_DIALOG, *to_pixels(CANCEL_POINT))
    if not wait_for(Screen.SETTINGS, SCREEN_TIMEOUT):
        raise UnsafeState("點了「取消」仍沒回到設定頁，已停止。")
