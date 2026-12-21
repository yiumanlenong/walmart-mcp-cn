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
    ]


if __name__ == "__main__":
    test_simplify_marks_new()
    test_tools_list()
    print("ok")
