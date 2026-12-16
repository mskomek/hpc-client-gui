import sys
from types import ModuleType

import pytest

pytest.importorskip("cryptography")

from cryptography.fernet import Fernet

from hpc_gui.services import private_profile_data as private_data


@pytest.fixture(autouse=True)
def reset_fernet_cache():
    private_data._reset_fernet_cache_for_tests()
    yield
    private_data._reset_fernet_cache_for_tests()


def test_failed_keyring_lookup_is_cached(monkeypatch, tmp_path):
    calls = 0

    class FailingKeyring(ModuleType):
        def get_password(self, service, username):
            nonlocal calls
            calls += 1
            raise RuntimeError("keyring is locked")

    monkeypatch.setitem(sys.modules, "keyring", FailingKeyring("keyring"))
    monkeypatch.setattr(private_data.secret_store, "is_available", lambda: False)
    monkeypatch.setattr(private_data, "app_data_dir", lambda: tmp_path)

    path = private_data._path("profile-1", "navigation")
    path.write_bytes(private_data._MAGIC + b"invalid encrypted payload")

    assert private_data.is_private_profile_data_available() is False
    assert private_data.is_private_profile_data_available() is False
    assert private_data.is_private_profile_data_available() is False
    assert private_data.load_private_profile_data("profile-1", "navigation", {}) == {}
    assert calls == 1


def test_successful_keyring_lookup_is_cached(monkeypatch, tmp_path):
    calls = 0
    key = Fernet.generate_key().decode("ascii")

    class Keyring(ModuleType):
        def get_password(self, service, username):
            nonlocal calls
            calls += 1
            return key

    monkeypatch.setitem(sys.modules, "keyring", Keyring("keyring"))
    monkeypatch.setattr(private_data.secret_store, "is_available", lambda: False)
    monkeypatch.setattr(private_data, "app_data_dir", lambda: tmp_path)

    assert private_data.is_private_profile_data_available() is True
    assert private_data.is_private_profile_data_available() is True
    private_data.save_private_profile_data(
        "profile-2", "navigation", {"path": "/remote/home"}
    )
    assert private_data.load_private_profile_data(
        "profile-2", "navigation", {}
    ) == {"path": "/remote/home"}
    assert calls == 1
