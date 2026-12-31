import pytest

import redeem_flow
from redeem_flow import Screen, UnsafeState, classify

ENTRY, INPUT, CONFIRM = (1, 1), (2, 2), (3, 3)
CANCEL = (4, 4)


class FakeGame:
    def __init__(self, confirm_leads_to, entry_leads_to=Screen.REDEEM_DIALOG, screen=Screen.SETTINGS):
        self.screen = screen
        self.leads_to = {ENTRY: entry_leads_to, CONFIRM: confirm_leads_to, CANCEL: Screen.SETTINGS}
        self.clicks = []

    def click(self, x, y):
        self.clicks.append((x, y))
        self.screen = self.leads_to.get((x, y), self.screen)


@pytest.fixture
def play(monkeypatch):
    def start(**kwargs):
        game = FakeGame(**kwargs)
        monkeypatch.setattr(redeem_flow, "current_screen", lambda: game.screen)
        monkeypatch.setattr(redeem_flow, "to_pixels", lambda point: CANCEL)
        monkeypatch.setattr(redeem_flow, "SCREEN_TIMEOUT", 0.05)
        monkeypatch.setattr(redeem_flow, "POLL_SECONDS", 0.001)
        monkeypatch.setattr(redeem_flow.pyautogui, "click", game.click)
        for name in ("press", "keyDown", "keyUp"):
            monkeypatch.setattr(redeem_flow.pyautogui, name, lambda key: None)
        monkeypatch.setattr(redeem_flow.pyperclip, "copy", lambda text: None)
        return game

    return start


def submit():
    return redeem_flow.submit_code("CODE123", ENTRY, INPUT, CONFIRM, 0.05)


@pytest.mark.parametrize(
    "anchor, guard, expected",
    [
        (202, 197, Screen.SETTINGS),
        (202, 178, Screen.SETTINGS),
        (57, 36, Screen.REDEEM_DIALOG),
        (36, 38, Screen.UNKNOWN),  # set-password dialog
        (36, 114, Screen.UNKNOWN),  # Alt+Tab overlay
        (0, 0, Screen.UNKNOWN),  # exclusive fullscreen read as black
    ],
)
def test_classify_measured_screens(anchor, guard, expected):
    assert classify(anchor, guard) is expected


def test_dialog_closing_means_success(play):
    play(confirm_leads_to=Screen.SETTINGS)
    assert submit() is True


def test_dialog_staying_open_means_rejected_and_can_be_closed(play):
    game = play(confirm_leads_to=Screen.REDEEM_DIALOG)
    assert submit() is False
    redeem_flow.close_dialog()
    assert game.screen is Screen.SETTINGS


def test_unknown_screen_after_confirm_is_not_reported_as_result(play):
    play(confirm_leads_to=Screen.UNKNOWN)
    with pytest.raises(UnsafeState):
        submit()


def test_nothing_is_clicked_when_not_on_settings_page(play):
    game = play(confirm_leads_to=Screen.SETTINGS, screen=Screen.UNKNOWN)
    with pytest.raises(UnsafeState):
        submit()
    assert game.clicks == []


@pytest.mark.parametrize("opened", [Screen.SETTINGS, Screen.UNKNOWN])
def test_stops_after_entry_click_when_redeem_dialog_did_not_open(play, opened):
    game = play(confirm_leads_to=Screen.SETTINGS, entry_leads_to=opened)
    with pytest.raises(UnsafeState):
        submit()
    assert game.clicks == [ENTRY]


def test_cancel_is_never_clicked_on_settings_page(play):
    game = play(confirm_leads_to=Screen.SETTINGS)
    with pytest.raises(UnsafeState):
        redeem_flow.close_dialog()
    assert game.clicks == []
