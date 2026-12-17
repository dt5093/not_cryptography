"""The test setup itself: a window must outlive its test's last repaint."""

import gc
import weakref

from PySide6.QtWidgets import QWidget


def test_windows_are_kept_until_the_test_is_cleaned_up(qtbot):
    w = QWidget()
    w.itself = w  # a cycle, like the ones in our games: only the garbage collector frees it
    ref = weakref.ref(w)
    qtbot.addWidget(w)
    del w
    gc.collect()
    assert ref() is not None
