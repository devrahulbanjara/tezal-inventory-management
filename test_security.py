"""The app has no login, so it relies on only being reachable from this computer."""
import asyncio
import os

import pytest
from fastapi import HTTPException
from starlette.testclient import TestClient

import main
import storage


def test_unknown_host_is_rejected():
    other = TestClient(main.app, base_url="http://attacker.example", follow_redirects=False)
    assert other.get("/").status_code == 400
    assert other.get("/api/products").status_code == 400


def test_cross_site_post_is_blocked(client):
    storage.add_product("T-001", "Test ring", 100, 250, 5)
    product = storage.get_product_by_code("T-001")
    res = client.post(f"/inventory/delete/{product['id']}",
                      headers={"Origin": "https://evil.example"})
    assert res.status_code == 403
    assert storage.get_product_by_code("T-001") is not None


def test_same_origin_post_is_allowed(client):
    storage.add_product("T-001", "Test ring", 100, 250, 5)
    product = storage.get_product_by_code("T-001")
    res = client.post(f"/inventory/delete/{product['id']}",
                      headers={"Origin": "http://127.0.0.1:8000"})
    assert res.status_code == 303
    assert storage.get_product_by_code("T-001") is None


def test_bill_route_does_not_serve_other_files():
    storage.get_all_products()  # creates data/products.json
    os.makedirs(main.BILL_DIR, exist_ok=True)
    # A raw request such as GET /bill/../data/./products.json (curl --path-as-is)
    # reaches the handler with these path parameters. HTTP clients normalise
    # "..", so call the handler directly.
    with pytest.raises(HTTPException) as exc:
        asyncio.run(main.serve_bill_image("..", "data", ".", "products.json"))
    assert exc.value.status_code == 404
