

import pytest as _pytest


@_pytest.fixture(autouse=True)
def _linux_station_by_default(monkeypatch, request):
    """Most tests model a Linux station (ALSA names, PTT via rigctld). Run them the same way on every OS;
    test_windows.py switches the platform on explicitly where it matters."""
    if request.node.module.__name__.endswith("test_windows"):
        return
    import hamlet.hostos as hostos
    monkeypatch.setattr(hostos, "IS_WINDOWS", False)
    monkeypatch.setattr(hostos, "IS_MAC", False)
