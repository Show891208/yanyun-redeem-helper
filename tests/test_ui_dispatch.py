import threading
import tkinter as tk

import pytest

from ui_dispatch import UiDispatcher


@pytest.fixture
def root():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk unavailable: {exc}")
    root.withdraw()
    yield root
    root.destroy()


def run_until(root, condition, timeout_ms=3000):
    waited = 0
    while not condition() and waited < timeout_ms:
        root.update()
        root.after(10)
        waited += 10


def test_call_from_worker_thread_runs_on_main_thread(root):
    dispatcher = UiDispatcher(root)
    ran_on = []

    worker = threading.Thread(target=lambda: dispatcher.call(lambda: ran_on.append(threading.current_thread())))
    worker.start()
    worker.join()
    run_until(root, lambda: ran_on)

    assert ran_on == [threading.main_thread()]


def test_failing_callback_does_not_stop_later_calls(root):
    dispatcher = UiDispatcher(root)
    ran = []
    root.report_callback_exception = lambda *args: None

    def boom():
        raise RuntimeError("boom")

    dispatcher.call(boom)
    dispatcher.call(lambda: ran.append(1))
    run_until(root, lambda: ran)

    assert ran == [1]
