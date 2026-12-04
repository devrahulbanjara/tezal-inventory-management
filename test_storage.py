"""Unit tests for stock arithmetic, order totals and safe saving in storage.py.

conftest.isolated_data points storage at a temporary folder for every test.
"""
import json
import os

import pytest

import storage


def _item(code, qty, cp=100.0, sp=250.0):
    return {"product_code": code, "product_name": "", "quantity": qty,
            "cost_price": cp, "selling_price": sp}


def _order(items, delivery_charge=0.0):
    return storage.create_order(
        store_name="Mero Choice Nepal", customer_name="Test Customer",
        customer_address="Test Address", customer_phone="", payment_method="Paid Online",
        notes="", items=items, bill_image_path="", channel="Other",
        delivery_charge=delivery_charge,
    )


@pytest.fixture
def product():
    ok, _ = storage.add_product("T-001", "Test ring", 100, 250, 5)
    assert ok
    return storage.get_product_by_code("T-001")


def test_order_deducts_stock_and_delete_restores_it(product):
    order_id, _ = _order([_item("T-001", 2)])
    assert storage.get_product_by_code("T-001")["stock"] == 3

    assert storage.delete_order(order_id)
    assert storage.get_product_by_code("T-001")["stock"] == 5


def test_order_cannot_oversell(product):
    with pytest.raises(ValueError, match="Only 5 of T-001"):
        _order([_item("T-001", 6)])
    assert storage.get_product_by_code("T-001")["stock"] == 5
    assert storage.get_all_orders() == []


def test_order_rows_for_same_product_are_added_up(product):
    # 3 + 3 on two rows is 6 units of a product with only 5 in stock.
    assert storage.check_order_items([_item("T-001", 3), _item("t-001", 3)]) is not None
    assert storage.check_order_items([_item("T-001", 3), _item("t-001", 2)]) is None


def test_order_rejects_unknown_product_and_bad_quantity(product):
    assert "not in inventory" in storage.check_order_items([_item("NOPE", 1)])
    assert "at least 1" in storage.check_order_items([_item("T-001", 0)])


def test_order_totals_are_rounded(product):
    order_id, _ = _order([_item("T-001", 3, cp=10.10, sp=19.99)], delivery_charge=50)
    order = storage.get_order_by_id(order_id)
    assert order["total_selling"] == 59.97
    assert order["total_cost"] == 30.3
    assert order["total_profit"] == 29.67
    assert order["delivery_charge"] == 50.0
    assert order["grand_total"] == 109.97


def test_invoice_number_not_reused_after_delete(product):
    first_id, first_inv = _order([_item("T-001", 1)])
    _, second_inv = _order([_item("T-001", 1)])
    storage.delete_order(first_id)
    _, third_inv = _order([_item("T-001", 1)])
    assert third_inv not in (first_inv, second_inv)
    assert third_inv.endswith("-003")


def test_stale_edit_does_not_overwrite_stock_change(product):
    # The edit form was opened while stock was 5, then an order sold 2.
    _order([_item("T-001", 2)])
    ok, msg = storage.update_product(product["id"], "T-001", "Test ring", 100, 250, 5,
                                     expected_stock=5)
    assert not ok and "changed to 3" in msg
    assert storage.get_product_by_code("T-001")["stock"] == 3

    ok, _ = storage.update_product(product["id"], "T-001", "Test ring", 100, 250, 8,
                                   expected_stock=3)
    assert ok
    assert storage.get_product_by_code("T-001")["stock"] == 8


def test_corrupt_file_is_never_overwritten(product):
    with open(storage.PRODUCTS_FILE, "w", encoding="utf-8") as f:
        f.write('[{"id": 1, "code": "T-0')  # truncated by a crash

    with pytest.raises(storage.StorageError):
        storage.add_product("T-002", "Another ring", 1, 2, 1)
    with open(storage.PRODUCTS_FILE, encoding="utf-8") as f:
        assert f.read() == '[{"id": 1, "code": "T-0'


def test_saves_leave_no_temp_files_and_make_daily_backup(product):
    storage.add_product("T-002", "Another ring", 1, 2, 1)
    leftovers = [f for f in os.listdir(storage.DATA_DIR) if f.startswith(".tmp-")]
    assert leftovers == []

    backups = os.listdir(storage.BACKUP_DIR)
    assert any(b.startswith("products-") for b in backups)
    with open(storage.PRODUCTS_FILE, encoding="utf-8") as f:
        assert any(p["code"] == "T-002" for p in json.load(f))


def test_create_order_route_rejects_oversell(client, product):
    res = client.post("/orders/create", data={
        "store_name": "Mero Choice Nepal", "channel": "Other",
        "customer_name": "Test Customer", "customer_address": "Test Address",
        "payment_method": "Paid Online",
        "product_code[]": "T-001", "product_name[]": "Test ring",
        "quantity[]": "9", "cost_price[]": "100", "selling_price[]": "250",
    })
    assert res.status_code == 303
    assert "left+in+stock" in res.headers["location"]
    assert storage.get_all_orders() == []
    assert storage.get_product_by_code("T-001")["stock"] == 5


def test_create_order_route_rejects_unknown_store(client, product):
    res = client.post("/orders/create", data={
        "store_name": "Some Other Shop", "channel": "Other",
        "customer_name": "Test Customer", "customer_address": "Test Address",
        "payment_method": "Paid Online",
        "product_code[]": "T-001", "quantity[]": "1",
        "cost_price[]": "100", "selling_price[]": "250",
    })
    assert "valid+store" in res.headers["location"]
    assert storage.get_all_orders() == []
