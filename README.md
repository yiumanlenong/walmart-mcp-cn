# 沃尔玛中国大卖场只读 MCP（walmart-mcp-cn）

只读查询沃尔玛中国大卖场（沃尔玛网上超市/沃尔玛 App 渠道，**不含山姆会员商店**）
的商品搜索、新品、商品详情、价格与库存（匿名，无需登录、无需签名），
以及导入登录令牌后的只读订单列表。

MCP（Model Context Protocol，模型上下文协议）服务端，stdio（标准输入输出）传输，
零依赖（Python 3.10+ 标准库），手写 JSON-RPC 实现
initialize / tools/list / tools/call。

## 工具

| 工具 | 说明 |
|---|---|
| `auth_status` | 登录状态（商品查询匿名可用；导入令牌后探活） |
| `resolve_store` | 按公开经纬度 + 行政区划代码查配送覆盖门店 |
| `search_products` | 关键词搜索，返回名称/卖点/标签/价格/库存 |
| `new_products` | 新品：扫描搜索或首页推荐，保留带「新品」标签的商品 |
| `get_product` | 商品详情：条码/副标题/重量/创建时间/图片/价格/库存 |
| `suggest_keywords` | 搜索联想词 |
| `list_orders` | 只读订单列表（需令牌；过滤收货地址/手机号/收货人姓名） |

## 运行

```bash
git clone https://github.com/yiumanlenong/walmart-mcp-cn.git
cd walmart-mcp-cn
python3 bin/walmart-mcp
# 或 pip install . 后运行 walmart-mcp-cn
```

在支持 MCP 的客户端里把 `python3 /path/to/walmart-mcp-cn/bin/walmart-mcp`
配置为 server 启动命令即可。需要 Python 3.10+。

门店可配置：环境变量 `WALMART_STORE_ID`、`WALMART_AREA_CODE`，
或每次调用传 `store_id` / `positioner` / 经纬度+`area_code`。
默认测试门店为沃尔玛购物广场深圳福星店（store_id 20269）。

## 限制

- 只读：不下单、不加购、不领券、不改地址/收藏。
- 新品是扫描范围内的「新品」标签商品，不是门店全量新品清单
  （接口无已验证的按上新排序参数，空关键词搜索返回 0 条）。
- 价格/库存随门店变化；会员价等登录后价格匿名查不到（返回为空）。
- 订单查询需登录令牌。可选登录态（2026-12-21 真实账号验证通过）：
  本人 iPhone Stream 抓沃尔玛**微信小程序**（优先小程序，App 抓包
  无业务请求），令牌在 `api-hyper.walmartmobile.cn` 请求的
  Authorization 头与 Cookie 的 `ut` 中同值（没有 X-Token 头）；
  用 `bin/import_auth.py` 导入 `~/.walmart-cn/auth.json`（0600）后
  `auth_status` 探活通过（只报状态不回传会员资料，客户端以
  X-Token 头发送令牌、服务端接受）。抓包原文件含完整登录凭证，
  提取后应删除。令牌有效期与互踢仍未验证。`list_orders` 已于
  2026-12-21 真实令牌实测（接口 `/oms-api/frontapi/myorder/query/list`，
  分页 `currentPage/itemsPerPage`；实测账号订单总数为 0，单条订单
  字段名未经真实订单验证，返回经白名单过滤）。订单详情未接
  （无真实订单号可测），状态筛选格式未验证、不暴露。
- 运行现状（截至 2026-12-30）：搜索接口会被防火墙限流，
  表现为 HTTP 403/429。实测 2026-12-21 下午起被拦，
  12-22、12-23、12-24、12-25 每日检查均首个关键词即 429，
  12-23 下午一度恢复、12-26 至 12-29 连续 4 天正常，
  12-30 响应中途断开（IncompleteRead）。必须低频使用：
  每关键词最多翻 2 页、关键词组间隔至少 2 秒，
  遇 403/429 立即停、不要重试，隔天再试通常自行恢复。
  可用性时好时坏，不保证每日定时任务都能取到数。

## 许可证

MIT。非官方项目，与沃尔玛公司无关；接口为公开前端资源逆向，
可能随官方改版失效，请低频使用。
