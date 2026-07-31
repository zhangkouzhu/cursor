---
name: stock-portfolio-report
description: 记录 A 股持仓快照、生成深度分析报告，并通过邮件发送。当用户发来券商持仓截图或持仓列表，要求"记录持仓""分析我的持仓""帮我看看仓位""生成持仓报告""把报告发到我邮箱"时使用。也用于按代码抓取 A 股/ETF 实时行情、计算盈亏归因与回本价、做情景分析与风格穿透。
license: MIT
compatibility: 需要 python3、网络访问（腾讯/新浪行情接口、SMTP 发信）。发信需配置 SMTP 环境变量，见 references/email-setup.md。
metadata:
  author: zhangkouzhu
  version: "1.0"
---

# A 股持仓记录与深度分析报告

把券商持仓截图/文本变成三样东西：一份归档的持仓快照、一份有数据支撑的深度分析报告、一封发到邮箱的 HTML 邮件。

## 何时使用

- 用户发来持仓截图或持仓列表，说"帮我记录一下""这是我的持仓"。
- 用户要求分析持仓、看仓位结构、评估风险。
- 用户要求把持仓报告发到邮箱。
- 需要抓取 A 股/ETF 实时行情做计算。

## 铁律

1. **绝不凭截图上的数字直接开始分析。** 截图会截断名称、四舍五入价格、遗漏昨收价。必须先用 `scripts/fetch_quotes.py` 拉实时行情核对，并补全截图没有的字段（昨收、涨跌幅、动态 PE、市值、52 周高低、均价、换手率）。核对不上要在报告里明确写出差异。
2. **所有数字必须由脚本算出，不许手算。** 用 `scripts/analyze.py`。手算盈亏、占比、回本价是本技能最常见的出错来源。
3. **凭据只从环境变量读，绝不写进仓库。** 仓库可能是公开的。见 `references/email-setup.md`。
4. **报告必须带免责声明，不得写成投资建议。** 用"情景/选项/代价"的措辞，而不是"买入/卖出"的指令。给出具体股数和金额是为了让用户能评估，不是替他决策。

## 工作流程

下文的 `scripts/xxx.py` 是相对技能目录的路径。从仓库根目录运行时要写全，例如：

```bash
SKILL=.cursor/skills/stock-portfolio-report
python3 $SKILL/scripts/fetch_quotes.py 300750
```

### 第 1 步：解析持仓，落盘快照

从截图或文本提取：证券名称、持仓数量、可用数量、现价、成本价、市值、盈亏、盈亏比例。名称被截断时（如"科创芯片ET…"）先留空代码，第 2 步用现价+涨跌幅比对确认。

写入 `portfolio/snapshots/YYYY-MM-DD.md`，并追加一行到 `portfolio/holdings.csv`。若仓库还没有这些目录，按 `assets/holdings-template.csv` 的表头新建。

### 第 2 步：核对行情

```bash
python3 scripts/fetch_quotes.py 300750 601138 588200 000688 --format table
```

代码前缀会自动推断（6/5 开头→沪市，0/3/1 开头→深市，4/8 开头→北交所），也可显式写 `sh588200`。指数用 `000688`（科创50）、`000001`（上证）、`399006`（创业板指）。

**用途**：确认被截断的标的身份（现价与涨跌幅同时吻合才算确认）、补全昨收以便算当日归因、拿到 PE/市值/52 周高低用于估值判断，以及拿到**今开/最高/最低/均价/收盘**用于判断当日 K 线质量（见第 4 步）。

### 第 3 步：算数

```bash
python3 scripts/analyze.py portfolio/holdings.csv --markdown > /tmp/metrics.md
```

输出：持仓明细与盈亏拆解、当日盈亏归因、回本价、52 周回撤、因子穿透、三档情景分析、减仓测算（含印花税）。直接把这些表格搬进报告。

自定义情景：`--scenario "悲观:588200=-20,601138=-15,300750=-8"`（可重复传入多个）。

### 第 4 步：补基本面与市场环境

用 WebSearch 逐个标的查，**每个标的至少查到这些**：

- 最近一期财报/业绩预告的具体数字（营收、净利、增速、毛利率、分业务收入）
- 市占率或行业地位的变化方向（份额是升还是降，比单季利润更能说明问题）
- 回购/分红/减持等资本行为，**要算出规模占总市值的比例**（10 亿回购对 1.1 万亿市值是 0.09%，属于信号而非买盘）
- 空头逻辑：为什么业绩好股价还跌？必须找到并写出来
- ETF 还要查：规模、份额变化、管理费+托管费、折溢价、成分行业分布、是否做过份额拆分

再查大盘环境：这波涨跌的成因、杠杆/拥挤度数据、后续关键事件时间表。

**份额拆分是 ETF 分析的高频坑**：拆分会改变份额数和净值，要确认券商是否已还原成本价，否则盈亏比例会被误读。

### 第 5 步：写报告

按 `references/analysis-framework.md` 的九节结构写到 `portfolio/analysis/YYYY-MM-DD-深度分析.md`。

核心要求：**结论先行**，第一节就给出最重要的判断；**因子穿透**必须做（"三个行业"常常是同一笔交易）；**风险要量化**成金额而不是形容词。

### 第 6 步：转 HTML 并发送

```bash
python3 scripts/render_html.py portfolio/analysis/2026-07-31-深度分析.md -o /tmp/report.html
python3 scripts/send_email.py --html /tmp/report.html --subject "持仓深度分析 · 2026-07-31" \
  --attach portfolio/analysis/2026-07-31-深度分析.md
```

收件人默认取 `MAIL_TO` 环境变量，可用 `--to` 覆盖。发送前先确认凭据已配置：

```bash
python3 scripts/send_email.py --check
```

## 依赖

```bash
pip install -r requirements.txt   # 仅需 markdown
```

`render_html.py` 在缺少 `markdown` 包时会退化为内置的简易转换器（表格/标题/加粗/列表可用），不会直接失败。

## 参考文档

- [分析报告的九节结构与检查清单](references/analysis-framework.md)
- [邮件发送配置（163/QQ/Gmail）与安全须知](references/email-setup.md)
- [行情接口字段说明与容错](references/data-sources.md)
