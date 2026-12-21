"""沃尔玛中国（大卖场）匿名只读接口客户端。

接口来自沃尔玛 App/小程序共用的 H5 前端公开资源逆向，2026-12-21 实测：
无需登录、无需签名。关键参数是 positioner（门店定位串，
格式 ``<storeId>-<deliveryType>-<distanceKm>``），缺失时搜索返回空列表。
只调用只读 GET 接口，不下单、不加购、不领券。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE_URL = "https://api-hyper.walmartmobile.cn"
# 公开测试门店：沃尔玛购物广场深圳福星店（2026-12-21 实测）。
# 可用环境变量或工具参数覆盖，不要把个人精确地址写进代码。
DEFAULT_STORE_ID = int(os.environ.get("WALMART_STORE_ID", "20269"))
DEFAULT_AREA_CODE = os.environ.get("WALMART_AREA_CODE", "440304")
CODE_VERSION = os.environ.get("WALMART_CODE_VERSION", "2026-11-30")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 MicroMessenger/8.0"
    ),
    "Content-Type": "application/json",
    "Code-version": CODE_VERSION,
    "Phone-model": "iOS",
    "X-PLATFORM": "ios",
    "Referer": "https://h5-happ.walmartmobile.cn/",
}

# 可选登录态：用户本人 Stream 抓沃尔玛微信小程序得到的令牌
# （在 Authorization 头与 Cookie 的 ut 中同值，无 X-Token 头），经
# bin/import_auth.py 导入到 ~/.walmart-cn/auth.json（0600）。
# 商品侧匿名已通，令牌用于 auth_status 探活与 list_orders 订单查询；
# 2026-12-21 真实令牌探活已验证通过（客户端以 X-Token 头发送，
# 服务端接受）；有效期/互踢仍未验证。
AUTH_PATH = os.environ.get(
    "WALMART_AUTH_PATH", os.path.expanduser("~/.walmart-cn/auth.json")
)


def _load_token() -> str:
    try:
        with open(AUTH_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return ""
    return str(data.get("x_token") or data.get("ut") or "").strip()


def _headers() -> dict:
    headers = dict(HEADERS)
    token = _load_token()
    if token:
        headers["X-Token"] = token
    return headers


class WalmartError(RuntimeError):
    pass


def _get(path: str, params: dict, *, raise_on_error: bool = True) -> dict:
    clean = {k: v for k, v in params.items() if v is not None and v != ""}
    url = BASE_URL + path + "?" + urllib.parse.urlencode(clean, doseq=True)
    req = urllib.request.Request(url, headers=_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as exc:
        detail = exc.read(500).decode("utf-8", "ignore")
        raise WalmartError(f"HTTP {exc.code} {path}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise WalmartError(f"网络错误 {path}: {exc.reason}") from exc
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise WalmartError(f"响应不是 JSON {path}: {body[:200]}") from exc
    if raise_on_error and str(data.get("code")) not in ("0", "200"):
        raise WalmartError(
            f"接口返回 code={data.get('code')} message={data.get('message')}"
        )
    return data


def resolve_store(longitude: float, latitude: float, area_code: str) -> dict:
    """按经纬度 + 行政区划代码查配送覆盖门店（公开坐标即可）。"""
    data = _get(
        "/ouser-web/frontapi/coverage/location",
        {"longitude": longitude, "latitude": latitude, "areaCode": area_code},
    )
    return data.get("data") or {}


def _store_context(args: dict) -> tuple[int, str, str]:
    """返回 (store_id, positioner, area_code)。给了经纬度则先解析门店。"""
    area_code = str(args.get("area_code") or DEFAULT_AREA_CODE)
    if args.get("longitude") is not None and args.get("latitude") is not None:
        coverage = resolve_store(
            float(args["longitude"]), float(args["latitude"]), area_code
        )
        stores = coverage.get("deliveryStoreList") or []
        if not stores:
            raise WalmartError("该位置无配送覆盖门店（deliveryStoreList 为空）")
        store = stores[0]
        store_id = int(store["storeId"])
        positioner = (
            f"{store_id}-{store.get('deliveryType', 1)}-"
            f"{store.get('storeDistance', 0)}"
        )
        return store_id, positioner, area_code
    store_id = int(args.get("store_id") or DEFAULT_STORE_ID)
    positioner = args.get("positioner") or f"{store_id}-1-0"
    return store_id, str(positioner), area_code


def _price_stock(mp_ids: list, store_id: int, positioner: str, area_code: str) -> dict:
    if not mp_ids:
        return {}
    data = _get(
        "/social-web/frontapi/searchresult/mp/pricestock/list",
        {
            "ids": mp_ids,
            "areaCode": area_code,
            "activityPlatform": 1,
            "priceType": 7,
            "stockType": 3,
            "storeId": store_id,
            "positioner": positioner,
        },
    )
    result = {}
    for item in data.get("data") or []:
        result[item.get("mpId")] = {
            "price": item.get("salePriceWithTax"),
            "market_price": item.get("marketPrice") or item.get("strikeThroughPrice"),
            "member_price": item.get("memberPrice"),
            "unit": item.get("unit"),
            "stock_num": item.get("stockNum"),
            "can_add_cart": item.get("canAddCart"),
        }
    return result


def _simplify(product: dict, prices: dict) -> dict:
    scripts = [s.get("scriptName") for s in product.get("scripts") or []]
    return {
        "mp_id": product.get("mpId"),
        "name": product.get("mpName"),
        "barcode": product.get("code"),
        "subtitle": product.get("subtitle"),
        "selling_points": product.get("sellingPoints") or [],
        "tags": [t for t in scripts if t],
        "is_new": "新品" in scripts,
        "store_id": product.get("storeId"),
        "store_name": product.get("storeName"),
        "delivery_tags": product.get("deliveryTags") or [],
        "in_stock": bool(product.get("stock")),
        "image": product.get("url600") or product.get("picUrl"),
        **prices.get(product.get("mpId"), {}),
    }


def _search_raw(keyword, request_type, page, page_size, store_id, positioner):
    data = _get(
        "/search/frontapi/search/list",
        {
            "keyword": keyword,
            "searchRequestType": request_type,
            # 分页参数是 pageNum（实测 page 无效，永远返回第一页）
            "pageNum": page,
            "pageSize": page_size,
            "storeId": store_id,
            "positioner": positioner,
        },
    )
    return data.get("data") or {}


def search_products(args: dict) -> dict:
    keyword = str(args.get("keyword") or "").strip()
    if not keyword:
        raise WalmartError("keyword 不能为空")
    store_id, positioner, area_code = _store_context(args)
    page = int(args.get("page") or 1)
    page_size = min(int(args.get("page_size") or 10), 50)
    raw = _search_raw(keyword, 3, page, page_size, store_id, positioner)
    products = raw.get("productList") or []
    prices = _price_stock(
        [p["mpId"] for p in products], store_id, positioner, area_code
    )
    return {
        "keyword": keyword,
        "store_id": store_id,
        "page": page,
        "page_size": page_size,
        "total_count": raw.get("totalCount"),
        "has_more": raw.get("hasMore"),
        "products": [_simplify(p, prices) for p in products],
    }


def new_products(args: dict) -> dict:
    """新品列表：扫描搜索/首页推荐结果，保留带「新品」标签的商品。

    说明（实测限制）：接口没有已验证的「按上新时间排序」参数，
    空关键词搜索返回 0 条。因此本工具扫描多页结果后按标签过滤，
    再按 mp_id 倒序（mp_id 前缀与创建日期对应，2026-12-21 实测
    261209… 的商品 createTime 为 2026-12-09）。结果是扫描范围内的
    新品，不是门店全量新品清单。
    """
    store_id, positioner, area_code = _store_context(args)
    keyword = str(args.get("keyword") or "").strip()
    limit = min(int(args.get("limit") or 20), 50)
    scan_pages = min(int(args.get("scan_pages") or 5), 10)
    request_type = 3 if keyword else 2  # 3=搜索，2=首页瀑布流（推荐）
    seen: dict[int, dict] = {}
    for page in range(1, scan_pages + 1):
        raw = _search_raw(keyword, request_type, page, 20, store_id, positioner)
        for product in raw.get("productList") or []:
            seen[product["mpId"]] = product
        if not raw.get("hasMore") and keyword:
            break
    fresh = [
        p
        for p in seen.values()
        if any(s.get("scriptName") == "新品" for s in p.get("scripts") or [])
    ]
    fresh.sort(key=lambda p: p["mpId"], reverse=True)
    fresh = fresh[:limit]
    prices = _price_stock(
        [p["mpId"] for p in fresh], store_id, positioner, area_code
    )
    return {
        "store_id": store_id,
        "keyword": keyword or None,
        "source": "搜索结果扫描" if keyword else "首页推荐扫描",
        "scanned_unique_products": len(seen),
        "new_tagged_count": len(fresh),
        "note": "仅含带「新品」标签且在扫描范围内出现的商品，非全量新品清单",
        "products": [_simplify(p, prices) for p in fresh],
    }


def get_product(args: dict) -> dict:
    mp_id = args.get("mp_id")
    if not mp_id:
        raise WalmartError("mp_id 不能为空")
    store_id, positioner, area_code = _store_context(args)
    data = _get(
        "/back-product-web2/frontapi/product/get",
        {
            "mpId": mp_id,
            "type": "1,2,3,5",
            "needChargingStock": 1,
            "storeId": store_id,
            "positioner": positioner,
        },
    )
    detail = data.get("data") or {}
    vo = detail.get("productVO") or {}
    info = detail.get("productInfoVO") or {}
    prices = _price_stock([int(mp_id)], store_id, positioner, area_code)
    create_ms = vo.get("createTime") or info.get("createTime")
    created = None
    if create_ms:
        created = datetime.fromtimestamp(
            create_ms / 1000, tz=timezone.utc
        ).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    media = detail.get("merchantProdMediaList") or []
    return {
        "mp_id": int(mp_id),
        "name": info.get("chineseName"),
        "barcode": vo.get("code"),
        "subtitle": info.get("subtitle"),
        "brand_name": vo.get("brandName") or info.get("brandName"),
        "category_name": vo.get("categoryName"),
        "gross_weight_kg": info.get("grossWeight"),
        "shelf_life_days": info.get("shelflifeDays") or vo.get("shelflifeDays"),
        "created_at": created,
        "store_id": vo.get("storeId") or store_id,
        "images": [m.get("pictureUrl") for m in media if m.get("pictureUrl")][:6],
        **prices.get(int(mp_id), {}),
    }


def suggest_keywords(args: dict) -> dict:
    keyword = str(args.get("keyword") or "").strip()
    if not keyword:
        raise WalmartError("keyword 不能为空")
    store_id, positioner, _ = _store_context(args)
    data = _get(
        "/search/frontapi/suggest/list",
        {"keyword": keyword, "storeId": store_id, "positioner": positioner},
    )
    return {
        "keyword": keyword,
        "suggestions": [d.get("keyword") for d in data.get("data") or []],
    }


def auth_status(_args: dict) -> dict:
    """匿名可用；已导入令牌时探活一次，只报状态不回传会员资料。"""
    base = {
        "login_required": False,
        "default_store_id": DEFAULT_STORE_ID,
        "default_area_code": DEFAULT_AREA_CODE,
    }
    if not _load_token():
        return {
            **base,
            "logged_in": False,
            "token_imported": False,
            "note": (
                "商品搜索/新品/详情/价格库存均为匿名接口，2026-12-21 实测无需登录、"
                "无需签名。订单查询（list_orders）需登录令牌：微信小程序抓包的 "
                "Authorization/Cookie ut（2026-12-21 已验证），用户本人抓包后"
                "经 bin/import_auth.py 导入。"
            ),
        }
    # 会员信息接口匿名返回 770012（没有登录或者登录超时），
    # 用它探活；响应里的个人资料直接丢弃，不返回、不记录。
    data = _get("/crm-web/frontapi/member/info/get", {}, raise_on_error=False)
    code = str(data.get("code"))
    logged_in = code in ("0", "200")
    return {
        **base,
        "logged_in": logged_in,
        "token_imported": True,
        "probe_code": code,
        "note": (
            "令牌有效（会员接口探活通过）；可用 list_orders 查订单。"
            if logged_in
            else "令牌已导入但探活未通过（可能已过期或被互踢），需重新抓包导入；"
            "商品侧匿名查询不受影响。"
        ),
    }


# 订单字段白名单：只回订单本身字段，收货地址/手机号/收货人姓名
# 即使接口返回也过滤掉（个人数据最小化）。
_ORDER_SCALAR_KEYS = (
    "orderId", "orderNo", "orderCode", "parentOrderId",
    "createTime", "orderTime", "submitTime", "payTime",
    "orderStatus", "status", "statusName", "orderStatusName",
    "statusDesc", "orderState", "stateName",
    "totalAmount", "payAmount", "actualAmount", "orderAmount",
    "totalPrice", "amount", "freight", "discountAmount",
    "storeId", "storeName", "deliveryType", "orderSource",
    "productCount", "totalQuantity", "quantity",
)
_ORDER_PRODUCT_LIST_KEYS = (
    "productList", "orderProductList", "productVOList",
    "items", "orderItems", "goodsList", "orderDetailList",
)
_ORDER_PRODUCT_KEYS = (
    "mpId", "productId", "productName", "mpName", "name", "goodsName",
    "quantity", "num", "count", "productNum", "buyNum",
    "price", "salePrice", "unitPrice", "spec", "specification",
)


def _fmt_time(value):
    if isinstance(value, (int, float)) and value > 10**11:
        return datetime.fromtimestamp(
            value / 1000, tz=timezone.utc
        ).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    return value


def _simplify_order(order: dict) -> dict:
    out = {}
    for key in _ORDER_SCALAR_KEYS:
        if key in order and isinstance(order[key], (str, int, float, bool)):
            out[key] = _fmt_time(order[key]) if "Time" in key else order[key]
    for list_key in _ORDER_PRODUCT_LIST_KEYS:
        products = order.get(list_key)
        if isinstance(products, list) and products:
            out["products"] = [
                {
                    k: p[k]
                    for k in _ORDER_PRODUCT_KEYS
                    if k in p and isinstance(p[k], (str, int, float, bool))
                }
                for p in products
                if isinstance(p, dict)
            ]
            break
    return out


def list_orders(args: dict) -> dict:
    """只读订单列表（需导入登录令牌）。

    接口 GET /oms-api/frontapi/myorder/query/list，2026-12-21 真实
    令牌实测 code 0；分页参数 currentPage/itemsPerPage（传 0 时
    接口校验报错证实）。orderStatus 筛选格式未验证，不暴露。
    返回字段经白名单过滤，不含收货地址/手机号/收货人姓名。
    """
    if not _load_token():
        return {
            "logged_in": False,
            "orders": [],
            "note": (
                "订单查询需要登录令牌：本人 Stream 抓沃尔玛微信小程序"
                "（令牌在 Authorization 头/Cookie ut 中），经 "
                "bin/import_auth.py 导入 ~/.walmart-cn/auth.json 后再查。"
                "商品搜索/新品/详情匿名可用，不受影响。"
            ),
        }
    page = max(int(args.get("page") or 1), 1)
    page_size = min(max(int(args.get("page_size") or 10), 1), 50)
    data = _get(
        "/oms-api/frontapi/myorder/query/list",
        {"currentPage": page, "itemsPerPage": page_size},
        raise_on_error=False,
    )
    code = str(data.get("code"))
    if code == "770012":
        raise WalmartError(
            "登录令牌已失效（770012 没有登录或者登录超时），"
            "需重新 Stream 抓沃尔玛微信小程序令牌并导入"
        )
    if code not in ("0", "200"):
        raise WalmartError(
            f"订单接口返回 code={code} message={data.get('message')}"
        )
    orders = data.get("data") or []
    return {
        "logged_in": True,
        "page": page,
        "page_size": page_size,
        "total_count": data.get("total"),
        "total_pages": data.get("totalPages"),
        "orders": [_simplify_order(o) for o in orders if isinstance(o, dict)],
        "note": "已过滤收货地址/手机号/收货人姓名，仅返回订单本身字段",
    }
