# loveandone

喜+1 — 由 GitHub Actions 定时监控 Epic Games Store 和 Steam 限时免费活动，通过 Bark 提醒手动领取，并发布不含凭据的静态活动页。

## GitHub 设置

此项目按 **GitHub Actions 托管监控**设计，不要求常驻本机进程。合并/推送配置后，由仓库所有者在 GitHub 仓库设置中完成以下操作；本项目代码无法替你创建 Secret 或更改仓库设置：

1. 在 **Settings → Secrets and variables → Actions → Secrets** 新建仓库 Secret `BARK_TOKEN`，填入 Bark 设备 token。不要把 token 放入 Variables、工作流文件或 Pages 前端。
2. 按需在 **Settings → Secrets and variables → Actions → Variables** 新建非敏感配置：`STORE_COUNTRY`（默认 `US`）、`STORE_LANGUAGE`（默认 `english`）、`EPIC_LOCALE`（默认 `en-US`）、`BARK_SERVER_URL`（默认 `https://api.day.app`，必须是 HTTPS 地址）。
3. 在 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。如果仓库启用了 `github-pages` Environment 的审批规则，也需由维护者按仓库策略处理。
4. 确认 Actions 在仓库中可用。工作流位于 `.github/workflows/monitor.yml`：每小时的第 17 分钟（UTC）运行一次，也提供 `workflow_dispatch` 手动入口。计划运行只在仓库默认分支执行；当前默认分支是 `master`。

成功启用 Pages 后，此仓库的项目站点预期地址为 **`https://ice-a.github.io/loveandone/`**。这是项目仓库 `ice-a/loveandone` 的路径；示例 `https://ice-a.github.io/love/` 只有在仓库名为 `love` 时才对应，不是当前仓库路径。当前没有假设 Pages 已启用，也没有在此处触发实际工作流或部署。

页面使用相对路径读取 `data/offers.json`，不把站点根目录写死为 `/`，可部署在 Pages 项目子路径。静态 JSON 仅含公开游戏信息、时间和数据源错误，不含 Bark token、账号凭据、Cookie 或 session token。GitHub Pages 只托管页面和数据，不能运行监控或安全保存密钥；监控由 Actions 执行，Bark token 由 Actions Secret 注入。

## 工作流行为

- Actions 每次运行 Python 单次扫描，运行单元测试、查询公开商店数据、发送 Bark 提醒，并部署 `site/` 静态文件。
- Bark 通知提供商店链接；用户仍需在 Steam/Epic 页面自行确认并领取。
- SQLite 去重状态通过带唯一运行 ID 的 Actions Cache 跨运行恢复。GitHub Cache 可能被清理或淘汰；缓存丢失时已通知活动可能再次推送。缓存只含公开活动 ID/时间，不保存凭据。
- 若某个数据源或 Bark 请求失败，运行会将非敏感错误写入快照并继续部署可用数据；工作流扫描步骤会显示失败状态。未配置 `BARK_TOKEN` 时不会扫描或发送通知，工作流会报错。
- 不使用 Steam/Epic 浏览器 Cookie、session token 或密码，不模拟登录，不调用未经支持的领取 API，也不替用户接受条款或入库。

## 平台能力与限制

- **Epic Games Store**：读取商店前端使用的免费游戏促销数据，只将原价大于零、促销价为零、且当前处于活动时间内的基础游戏作为候选。该数据接口没有公开 API 文档或稳定性承诺；接口异常会显示在页面快照中。
- **Steam**：读取商店免费促销搜索候选，再逐个核验商品详情，只纳入原价大于零且当前 100% 折扣的游戏；永久免费游戏、DLC 和试玩版不作为领取活动推送。公开 Steamworks Web API 文档没有面向消费者的自动领取接口；使用的商店搜索/详情端点也没有稳定性承诺，搜索结果受区域与数量限制，不能保证覆盖所有活动。Steam 商品数据通常不提供可靠促销结束时间，页面会提示到商店核对。
- **不自动入库**：目前没有从公开官方文档验证到安全、受支持的消费者领取 API。自动登录或模拟领取需要处理账号凭据、会话和条款交互，因而不在实现范围内。

## 开发测试

需要 Python 3.11 或更新版本，无第三方运行时依赖。测试只使用模拟数据，不访问商店或 Bark：

```powershell
python -m unittest discover -v
```

## 数据来源参考

- [Epic 免费游戏页面](https://store.epicgames.com/en-US/free-games)；监控使用其商店前端数据端点，该端点未公开文档。
- [Steam 商店搜索](https://store.steampowered.com/search/?maxprice=free&specials=1) 和 [Steam 商品详情](https://store.steampowered.com/api/appdetails?appids=440&cc=US&l=en)。
- [Steamworks Web API 概览](https://partner.steamgames.com/doc/webapi_overview) 与 [API 参考](https://partner.steamgames.com/doc/webapi)。
- [Bark API 使用说明](https://github.com/Finb/Bark#usage)。
