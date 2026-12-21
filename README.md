# 沃尔玛中国大卖场只读 MCP（walmart-mcp-cn）

只读查询沃尔玛中国大卖场（沃尔玛网上超市/沃尔玛 App 渠道，**不含山姆会员商店**）
的商品搜索、新品、商品详情、价格与库存。匿名接口，无需登录、无需签名。

MCP（Model Context Protocol，模型上下文协议）服务端，stdio（标准输入输出）传输，
零依赖（Python 3.10+ 标准库），手写 JSON-RPC 实现
initialize / tools/list / tools/call。

## 工具

| 工具 | 说明 |
|---|---|
| `auth_status` | 登录状态（匿名，无需登录；订单未实现） |
| `resolve_store` | 按公开经纬度 + 行政区划代码查配送覆盖门店 |
| `search_products` | 关键词搜索，返回名称/卖点/标签/价格/库存 |
| `new_products` | 新品：扫描搜索或首页推荐，保留带「新品」标签的商品 |
| `get_product` | 商品详情：条码/副标题/重量/创建时间/图片/价格/库存 |
| `suggest_keywords` | 搜索联想词 |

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

- 只读：不下单、不加购、不领券、不改地址/收藏；不收集任何登录态。
- 新品是扫描范围内的「新品」标签商品，不是门店全量新品清单
  （接口无已验证的按上新排序参数，空关键词搜索返回 0 条）。
- 价格/库存随门店变化；会员价等登录后价格查不到（匿名返回为空）。
- 订单查询未实现（需小程序/App 登录令牌）。

## 许可证

MIT。非官方项目，与沃尔玛公司无关；接口为公开前端资源逆向，
可能随官方改版失效，请低频使用。
