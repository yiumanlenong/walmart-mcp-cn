"""零依赖 stdio MCP 服务端（JSON-RPC）。

MCP（Model Context Protocol，模型上下文协议） over stdio：
实现 initialize / notifications/initialized / ping / tools/list / tools/call。
选零依赖手写而非 mcp 包：本机实测可直接跑通，且开源分发无安装负担。
"""

from __future__ import annotations

import json
import sys

from . import client

STORE_PROPS = {
    "store_id": {
        "type": "integer",
        "description": "门店编号，如深圳福星店 20269、东莞鸿福路店 20041；缺省用环境变量 WALMART_STORE_ID 或 20269",
    },
    "positioner": {
        "type": "string",
        "description": "门店定位串 <storeId>-<deliveryType>-<distanceKm>；缺省按 <store_id>-1-0 构造",
    },
    "longitude": {"type": "number", "description": "公开经度（与 latitude、area_code 一起用于解析覆盖门店）"},
    "latitude": {"type": "number", "description": "公开纬度"},
    "area_code": {"type": "string", "description": "行政区划代码，如深圳 440300、东莞 441900"},
}

TOOLS = [
    {
        "name": "auth_status",
        "description": "登录状态：商品查询匿名只读无需登录；订单查询需导入抓包令牌，导入后探活",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": client.auth_status,
    },
    {
        "name": "resolve_store",
        "description": "按公开经纬度+行政区划代码查配送覆盖的沃尔玛门店（返回 store_id 与 positioner 构造信息）",
        "inputSchema": {
            "type": "object",
            "properties": {
                "longitude": {"type": "number"},
                "latitude": {"type": "number"},
                "area_code": {"type": "string"},
            },
            "required": ["longitude", "latitude", "area_code"],
        },
        "handler": lambda a: client.resolve_store(
            float(a["longitude"]), float(a["latitude"]), str(a["area_code"])
        ),
    },
    {
        "name": "search_products",
        "description": "按关键词搜索沃尔玛大卖场商品（匿名），返回名称、卖点、标签（含新品）、价格、库存",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string"},
                "page": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
                **STORE_PROPS,
            },
            "required": ["keyword"],
        },
        "handler": client.search_products,
    },
    {
        "name": "new_products",
        "description": "新品列表：扫描搜索（给 keyword）或首页推荐（不给 keyword），保留带「新品」标签的商品并附价格/卖点；扫描范围内结果，非全量清单",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "可选，如「牛奶」「零食」；不给则扫描首页推荐"},
                "limit": {"type": "integer", "default": 20},
                "scan_pages": {"type": "integer", "default": 5},
                **STORE_PROPS,
            },
        },
        "handler": client.new_products,
    },
    {
        "name": "get_product",
        "description": "商品详情：名称、条码、副标题、重量、保质期、创建时间、图片、价格、库存",
        "inputSchema": {
            "type": "object",
            "properties": {"mp_id": {"type": "integer"}, **STORE_PROPS},
            "required": ["mp_id"],
        },
        "handler": client.get_product,
    },
    {
        "name": "suggest_keywords",
        "description": "搜索联想词",
        "inputSchema": {
            "type": "object",
            "properties": {"keyword": {"type": "string"}, **STORE_PROPS},
            "required": ["keyword"],
        },
        "handler": client.suggest_keywords,
    },
    {
        "name": "list_orders",
        "description": "只读订单列表（需导入登录令牌，见 auth_status）；返回订单号/时间/状态/金额/商品摘要，已过滤收货地址/手机号/收货人姓名",
        "inputSchema": {
            "type": "object",
            "properties": {
                "page": {"type": "integer", "default": 1},
                "page_size": {"type": "integer", "default": 10},
            },
        },
        "handler": client.list_orders,
    },
]


def _send(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(request: dict) -> dict | None:
    method = request.get("method")
    req_id = request.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": (request.get("params") or {}).get(
                    "protocolVersion", "2024-11-05"
                ),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "walmart-mcp-cn", "version": "0.1.0"},
            },
        }
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {k: t[k] for k in ("name", "description", "inputSchema")}
                    for t in TOOLS
                ]
            },
        }
    if method == "tools/call":
        params = request.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        tool = next((t for t in TOOLS if t["name"] == name), None)
        if tool is None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"未知工具 {name}"},
            }
        try:
            result = tool["handler"](args)
            text = json.dumps(result, ensure_ascii=False, indent=2)
            is_error = False
        except Exception as exc:  # 接口错误原样返回，不崩溃
            text = f"错误：{exc}"
            is_error = True
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": text}],
                "isError": is_error,
            },
        }
    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"不支持的方法 {method}"},
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(request)
        if response is not None:
            _send(response)


if __name__ == "__main__":
    main()
