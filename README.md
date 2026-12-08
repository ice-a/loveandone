# loveandone

喜+1 — 由 GitHub Actions 定时监控 Epic Games Store 和 Steam 的限时免费促销，通过 Bark 和/或飞书机器人提醒手动领取，并发布不含凭据的静态活动页。

## GitHub 设置

项目使用 GitHub Actions 执行周期监控，GitHub Pages 只展示公开促销快照。维护者需在仓库 **Settings → Secrets and variables → Actions** 中配置：

| 名称 | 类型 | 用途 |
|---|---|---|
| `BARK_TOKENS` | Secret | 可选，多个 Bark 设备 token，以逗号分隔；优先于旧的单值 Secret |
| `BARK_TOKEN` | Secret | 可选，兼容旧配置；仅当 `BARK_TOKENS` 未提供有效值时使用 |
| `FEISHU_WEBHOOKS` | Secret | 可选，多个飞书自定义机器人 Webhook URL，以逗号分隔 |

至少配置一个有效通知目标。分隔符两侧空白会被去除，空目标会忽略；请勿把 token 或 Webhook URL 放进仓库文件、Actions Variables、页面、公开 JSON 或 issue。为避免通知去重状态变化，目标列表应尽量保持顺序稳定；增加目标时建议追加到末尾。单个目标失败不会阻断其他目标，失败目标会在后续扫描重试；已成功的目标不会重复收到同一活动。错误日志只包含渠道、目标序号和通用错误，不包含 URL、token 或响应正文。

可按需在 **Variables** 配置非敏感值：`STORE_COUNTRY`（默认 `US`）、`STORE_LANGUAGE`（默认 `english`）、`EPIC_LOCALE`（默认 `en-US`）和 `BARK_SERVER_URL`（默认 `https://api.day.app`，必须为 HTTPS）。

飞书机器人需使用受支持的官方 Webhook 主机（`open.feishu.cn` 或 `open.larksuite.com`），文本内容包含“限时免费”关键词。若机器人开启签名校验，本版本不支持签名 Secret；请使用适合当前集成方式的机器人安全设置，不要把签名值写入仓库或 Variables。

在 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。工作流 `.github/workflows/monitor.yml` 在每小时第 17 分钟（UTC）自动运行，也保留 `workflow_dispatch` 手动入口；本次实现与验证不会触发实际扫描、通知或部署。Actions 可能需要 `contents: read`、`pages: write`、`id-token: write` 权限，仓库所有者需按仓库策略确认 Pages Environment 的审批规则。

启用 Pages 后，当前仓库的项目站点预期地址为 **`https://ice-a.github.io/loveandone/`**。示例 `https://ice-a.github.io/love/` 对应仓库名 `love`，不是本仓库路径。页面通过相对路径读取 JSON，兼容 GitHub Pages 项目子路径。静态页面和 `site/data/offers.json` 只包含公开促销信息；GitHub Pages 不运行周期任务，也不保存密钥。

## 工作流与数据安全

- Actions 每次运行 Python 单次扫描，读取公开商店数据，逐个发送配置的通知，并把静态页面与活动快照部署到 Pages。
- SQLite 去重状态通过 Actions Cache 跨运行保存。缓存可能被清理，届时之前的活动可能再次通知；数据库只保存公开活动 ID、时间和通知目标的渠道/序号，不保存 token 或 Webhook URL。旧版 Bark 去重记录会迁移到第一个 Bark 目标。
- 单个数据源或通知目标失败时，会记录不含秘密的错误并继续处理其余数据源/目标；扫描失败仍会让工作流最终显示失败状态。快照仅包含公开活动和非敏感错误。
- **部署故障说明：**此前一轮提供的日志显示 `deploy-pages@v4` 未找到 `github-pages` artifact，尽管 Configure Pages 与 Upload static site 步骤标记成功。上传 artifact 的 name/ID 及完整日志不可用，因此底层原因无法确认；没有基于猜测修改部署步骤。不要把该现象归因于特定 action、权限或 GitHub 服务问题。
- 不使用 Steam/Epic 浏览器 Cookie、session token 或密码，不模拟登录，不自动领取、不调用未经支持的领取 API，也不替用户接受条款或入库。

## 平台能力与限制

- **Epic Games Store**：读取商店前端使用的免费游戏促销数据，只将原价大于零、促销价为零且当前处于活动时间内的基础游戏作为候选。数据接口未公开文档或稳定性承诺；接口异常会出现在监控结果中。
- **Steam**：读取商店免费促销候选并逐个核验商品详情，只纳入原价大于零且当前 100% 折扣的游戏；永久免费游戏、DLC 和试玩版不会作为领取活动推送。公开 Steamworks Web API 文档没有面向消费者的自动领取接口；商店搜索/详情端点没有稳定性承诺，搜索结果受区域与数量限制。Steam 商品数据通常没有可靠促销结束时间，页面会提示到商店核对。
- **需要手动领取**：通知和页面提供官方商店链接，用户需在 Steam/Epic 页面自行确认并领取；没有验证到安全、受支持的消费者领取 API。

## 开发测试

需要 Python 3.11 或更新版本，无第三方运行时依赖。测试使用模拟数据，不访问商店、Bark 或飞书：

```powershell
python -m unittest discover -v
```

## 数据来源参考

- [Epic 免费游戏页面](https://store.epicgames.com/en-US/free-games)；监控使用其商店前端数据端点，该端点未公开文档。
- [Steam 商店搜索](https://store.steampowered.com/search/?maxprice=free&specials=1) 和 [Steam 商品详情](https://store.steampowered.com/api/appdetails?appids=440&cc=US&l=en)。
- [Steamworks Web API 概览](https://partner.steamgames.com/doc/webapi_overview) 与 [API 参考](https://partner.steamgames.com/doc/webapi)。
- [Bark API 使用说明](https://github.com/Finb/Bark#usage)。
- [飞书自定义机器人 Webhook 文档](https://open.feishu.cn/document/client-docs/bot-v3/add-custom-bot)。
