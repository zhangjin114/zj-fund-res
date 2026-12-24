# 资金研究台

一个纯静态研究站点（GitHub Pages 部署）。

## 页面

| 文件 | 说明 |
|---|---|
| `index.html` | 导航台 |
| `permanent_portfolio.html` | 哈利·布朗永久投资组合回测（含刷新最新数据按钮） |
| `bank_dashboard.html` | 银行股息率看板 |
| `national_team/dashboard.html` | 沪深300 国家队监控 |

## 数据更新

- **永久组合内置数据**：`pp_data.js`，可用 `python fetch_pp_data.py` 重新生成（东财优先、腾讯降级）。
- **国家队数据**：`cd national_team && python monitor.py`，生成 `national_team_data.js`。

## 部署

GitHub Pages，从 `main` 分支根目录发布。仓库需为公开（免费版 Pages 要求）。
