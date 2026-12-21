import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from walmart_mcp_cn import client
from walmart_mcp_cn.server import handle


def test_simplify_marks_new():
    product = {
        "mpId": 1,
        "mpName": "示例",
        "scripts": [{"scriptName": "新品"}],
        "sellingPoints": ["卖点"],
        "stock": 1,
    }
    out = client._simplify(product, {1: {"price": 9.9}})
    assert out["is_new"] is True and out["price"] == 9.9


def test_tools_list():
    resp = handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = [t["name"] for t in resp["result"]["tools"]]
    assert names == [
        "auth_status",
        "resolve_store",
        "search_products",
        "new_products",
        "get_product",
        "suggest_keywords",
        "list_orders",
    ]


def test_simplify_order_filters_pii():
    order = {
        "orderId": "123", "totalAmount": 9.9, "statusName": "已完成",
        "receiverName": "张三", "receiverMobile": "13800000000",
        "receiverAddress": "某地址",
        "productList": [{"mpName": "牛奶", "quantity": 2, "mobile": "138"}],
    }
    out = client._simplify_order(order)
    assert out["orderId"] == "123" and out["products"][0]["mpName"] == "牛奶"
    assert "receiverName" not in out and "receiverMobile" not in out
    assert "receiverAddress" not in out and "mobile" not in out["products"][0]


if __name__ == "__main__":
    test_simplify_marks_new()
    test_tools_list()
    test_simplify_order_filters_pii()
    print("ok")
