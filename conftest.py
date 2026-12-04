import os

import pytest
from starlette.testclient import TestClient

import invoice_generator as ig
import main
import storage


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """Run every test against a throwaway data/ and bill/ folder.

    The tests must never touch the shop's real data/products.json,
    data/orders.json or bill/ images.
    """
    storage.configure(str(tmp_path / "data"))
    monkeypatch.setattr(main, "BILL_DIR", str(tmp_path / "bill"))
    monkeypatch.setattr(ig, "BILL_DIR", str(tmp_path / "bill"))
    yield tmp_path
    storage.configure(os.path.join(storage.BASE_DIR, "data"))


@pytest.fixture
def client():
    return TestClient(main.app, base_url="http://127.0.0.1:8000", follow_redirects=False)
