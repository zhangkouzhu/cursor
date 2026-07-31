#!/usr/bin/env python3
"""持仓分析计算器：盈亏归因、回本价、因子穿透、情景分析、减仓测算。

用法:
    python3 analyze.py portfolio/holdings.csv --markdown
    python3 analyze.py holdings.csv --factor "601138=AI算力硬件,588200=AI算力硬件,300750=新能源" \\
        --scenario "悲观:588200=-20,601138=-15,300750=-8" \\
        --scenario "乐观:588200=25,601138=20,300750=10" \\
        --trim 601138 --trim-target 45 --markdown

输入 CSV 需包含表头，至少有以下列（列名容错，见 COLUMN_ALIASES）:
    security_name / name, security_code / code, shares, cost_price
可选列: factor（用于风格穿透）、snapshot_date（有多期时自动取最新一期）
"""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_quotes import fetch  # noqa: E402

STAMP_DUTY = 0.0005  # 股票卖出印花税 0.05%（单边）；ETF 免征

COLUMN_ALIASES = {
    "name": ("security_name", "name", "名称", "证券名称"),
    "code": ("security_code", "code", "代码", "证券代码"),
    "shares": ("shares", "quantity", "持仓", "持仓数量"),
    "cost": ("cost_price", "cost", "成本价"),
    "factor": ("factor", "factor_group", "因子", "风格"),
    "date": ("snapshot_date", "date", "日期"),
}


def _pick(row: dict, key: str) -> str | None:
    for alias in COLUMN_ALIASES[key]:
        if alias in row and str(row[alias]).strip():
            return str(row[alias]).strip()
    return None


def load_holdings(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise SystemExit(f"[error] {path} 中没有持仓数据")

    dates = {_pick(r, "date") for r in rows if _pick(r, "date")}
    if len(dates) > 1:
        latest = max(dates)
        rows = [r for r in rows if _pick(r, "date") == latest]
        print(f"[info] CSV 含多期快照，只分析最新一期 {latest}", file=sys.stderr)

    holdings = []
    for row in rows:
        code, shares, cost = _pick(row, "code"), _pick(row, "shares"), _pick(row, "cost")
        if not (code and shares and cost):
            print(f"[warn] 跳过字段不全的行: {row}", file=sys.stderr)
            continue
        holdings.append(
            {
                "name": _pick(row, "name") or code,
                "code": code,
                "shares": float(shares.replace(",", "")),
                "cost": float(cost.replace(",", "")),
                "factor": _pick(row, "factor"),
            }
        )
    if not holdings:
        raise SystemExit("[error] 没有解析出有效持仓")
    return holdings


def enrich(holdings: list[dict], factor_overrides: dict[str, str]) -> list[dict]:
    quotes = {q["code"]: q for q in fetch([h["code"] for h in holdings])}
    for h in holdings:
        q = quotes.get(h["code"])
        if not q or q.get("price") in (None, 0):
            raise SystemExit(f"[error] 未取到 {h['code']} 的行情，无法计算")
        h["quote"] = q
        h["price"] = q["price"]
        h["prev_close"] = q.get("prev_close")
        h["mv"] = h["shares"] * h["price"]
        h["cost_amt"] = h["shares"] * h["cost"]
        h["pnl"] = h["mv"] - h["cost_amt"]
        h["pnl_pct"] = h["pnl"] / h["cost_amt"] * 100 if h["cost_amt"] else 0.0
        h["today_pnl"] = h["shares"] * (h["price"] - h["prev_close"]) if h["prev_close"] else None
        h["breakeven_pct"] = (h["cost"] / h["price"] - 1) * 100
        hi = q.get("high_52w")
        h["dd_52w_pct"] = (h["price"] / hi - 1) * 100 if hi else None
        h["is_fund"] = h["code"].startswith(("5", "1"))
        if h["code"] in factor_overrides:
            h["factor"] = factor_overrides[h["code"]]
        h["factor"] = h["factor"] or "未分类"
    return holdings


def totals(holdings: list[dict]) -> dict:
    mv = sum(h["mv"] for h in holdings)
    cost = sum(h["cost_amt"] for h in holdings)
    prev_mv = sum(h["shares"] * h["prev_close"] for h in holdings if h["prev_close"])
    return {
        "mv": mv,
        "cost": cost,
        "pnl": mv - cost,
        "pnl_pct": (mv - cost) / cost * 100 if cost else 0.0,
        "prev_mv": prev_mv,
        "today_pnl": mv - prev_mv if prev_mv else None,
        "today_pct": (mv / prev_mv - 1) * 100 if prev_mv else None,
        "prev_pnl": prev_mv - cost if prev_mv else None,
        "breakeven_pct": (cost / mv - 1) * 100 if mv else 0.0,
    }


def parse_kv(spec: str) -> dict[str, str]:
    out = {}
    for item in spec.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def parse_scenario(spec: str) -> tuple[str, dict[str, float]]:
    label, _, rest = spec.partition(":")
    return label.strip(), {k: float(v) for k, v in parse_kv(rest).items()}


def n(value, digits=2, pct=False, sign=False):
    if value is None:
        return "-"
    fmt = f"{{:{'+' if sign else ''},.{digits}f}}"
    return fmt.format(value) + ("%" if pct else "")


def render(holdings: list[dict], t: dict, scenarios, trim, trim_target) -> str:
    out: list[str] = []
    w = out.append

    w("## 持仓明细与盈亏拆解\n")
    w("| 标的 | 代码 | 持仓 | 现价 | 成本价 | 市值（元） | 成本额（元） | 浮动盈亏（元） | 盈亏% | 占比 |")
    w("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for h in holdings:
        w(
            f"| {h['name']} | {h['code']} | {h['shares']:,.0f} | {h['price']:g} | {h['cost']:g} "
            f"| {n(h['mv'])} | {n(h['cost_amt'])} | **{n(h['pnl'], sign=True)}** "
            f"| {n(h['pnl_pct'], pct=True, sign=True)} | {n(h['mv'] / t['mv'] * 100, pct=True)} |"
        )
    w(
        f"| **合计** | | | | | **{n(t['mv'])}** | **{n(t['cost'])}** "
        f"| **{n(t['pnl'], sign=True)}** | **{n(t['pnl_pct'], pct=True, sign=True)}** | 100% |"
    )

    if t["today_pnl"] is not None:
        w("\n## 当日盈亏归因\n")
        w("| 标的 | 昨收 | 今开 | 最高 | 最低 | 收盘 | 涨跌幅 | 当日盈亏（元） |")
        w("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for h in holdings:
            q = h["quote"]
            w(
                f"| {h['name']} | {n(h['prev_close'], 3)} | {n(q.get('open'), 3)} | {n(q.get('high'), 3)} "
                f"| {n(q.get('low'), 3)} | {n(h['price'], 3)} | {n(q.get('change_pct'), 2, pct=True, sign=True)} "
                f"| {n(h['today_pnl'], sign=True)} |"
            )
        w(f"| **合计** | | | | | | **{n(t['today_pct'], pct=True, sign=True)}** | **{n(t['today_pnl'], sign=True)}** |")
        w(f"\n昨日收盘时账户浮动盈亏为 {n(t['prev_pnl'], sign=True)} 元"
          f"（{n(t['prev_pnl'] / t['cost'] * 100, pct=True, sign=True)}）。")

    w("\n## 回本线与 52 周回撤\n")
    w("| 标的 | 现价 | 成本价 | 回本还需 | 52周最高 | 距高点回撤 | 52周最低 |")
    w("| --- | --- | --- | --- | --- | --- | --- |")
    for h in holdings:
        q = h["quote"]
        be = (
            f"已盈利（跌 {abs(h['breakeven_pct']):.2f}% 回吐全部浮盈）"
            if h["breakeven_pct"] < 0
            else f"**{n(h['breakeven_pct'], pct=True, sign=True)}**"
        )
        w(
            f"| {h['name']} | {h['price']:g} | {h['cost']:g} | {be} | {n(q.get('high_52w'), 3)} "
            f"| {n(h['dd_52w_pct'], pct=True, sign=True)} | {n(q.get('low_52w'), 3)} |"
        )
    w(f"\n账户整体回本需上涨 **{n(t['breakeven_pct'], pct=True, sign=True)}**。")

    groups: dict[str, float] = {}
    for h in holdings:
        groups[h["factor"]] = groups.get(h["factor"], 0.0) + h["mv"]
    if len(groups) > 1 or "未分类" not in groups:
        w("\n## 因子穿透（真实敞口）\n")
        w("| 驱动因子 | 涉及标的 | 敞口金额（元） | 占比 |")
        w("| --- | --- | --- | --- |")
        for factor, amount in sorted(groups.items(), key=lambda kv: -kv[1]):
            names = "、".join(h["name"] for h in holdings if h["factor"] == factor)
            w(f"| {factor} | {names} | {n(amount)} | **{n(amount / t['mv'] * 100, pct=True)}** |")
        top, top_amt = max(groups.items(), key=lambda kv: kv[1])
        if top_amt / t["mv"] > 0.5:
            w(f"\n最大单一因子「{top}」占 {top_amt / t['mv'] * 100:.2f}%，"
              f"超过组合半数，标的数量带来的分散感是假的。")

    if scenarios:
        w("\n## 情景分析（持仓不动）\n")
        w("| 情景 | 假设 | 账户市值（元） | 较当前 | 累计盈亏（元） |")
        w("| --- | --- | --- | --- | --- |")
        for label, moves in scenarios:
            new_mv = sum(h["mv"] * (1 + moves.get(h["code"], 0) / 100) for h in holdings)
            assume = "、".join(
                f"{h['name']} {moves[h['code']]:+g}%" for h in holdings if h["code"] in moves
            ) or "维持不变"
            w(
                f"| **{label}** | {assume} | {n(new_mv)} "
                f"| {n(new_mv - t['mv'], sign=True)}（{n(new_mv / t['mv'] * 100 - 100, pct=True, sign=True)}） "
                f"| {n(new_mv - t['cost'], sign=True)}（{n((new_mv - t['cost']) / t['cost'] * 100, pct=True, sign=True)}） |"
            )
        span = [sum(h["mv"] * (1 + m.get(h["code"], 0) / 100) for h in holdings) for _, m in scenarios]
        w(f"\n情景区间跨度 {n(max(span) - min(span))} 元，约为当前市值的 "
          f"{(max(span) - min(span)) / t['mv'] * 100:.1f}%。这是当前结构下的正常波动量级，"
          f"请先确认该金额在可承受范围内。")

    if trim:
        target = next((h for h in holdings if h["code"] == trim), None)
        if not target:
            print(f"[warn] --trim {trim} 不在持仓中，跳过减仓测算", file=sys.stderr)
        else:
            w(f"\n## 减仓测算：{target['name']}（把「{target['factor']}」敞口降到 {trim_target:g}%）\n")
            factor_mv = groups[target["factor"]]
            lot = 100
            plan = None
            for sell in range(lot, int(target["shares"]) + 1, lot):
                if (factor_mv - sell * target["price"]) / t["mv"] * 100 <= trim_target:
                    plan = sell
                    break
            if plan is None:
                w(f"即使清空 {target['name']}，该因子敞口仍为 "
                  f"{(factor_mv - target['shares'] * target['price']) / t['mv'] * 100:.2f}%，需同时减其他标的。")
            else:
                cash = plan * target["price"]
                realized = plan * (target["price"] - target["cost"])
                duty = 0 if target["is_fund"] else cash * STAMP_DUTY
                w("| 项目 | 数值 |")
                w("| --- | --- |")
                w(f"| 减持股数 | {plan:,} 股（剩余 {target['shares'] - plan:,.0f} 股） |")
                w(f"| 回笼现金 | {n(cash)} 元 |")
                w(f"| 兑现盈亏 | {n(realized, sign=True)} 元 |")
                w(f"| 印花税（卖出 0.05%，ETF 免征） | {n(duty)} 元 |")
                w(f"| 调整后「{target['factor']}」敞口 | {n((factor_mv - cash) / t['mv'] * 100, pct=True)} |")
                w(f"| 调整后现金占比 | {n(cash / t['mv'] * 100, pct=True)} |")

    w(f"\n> 数据时间：{holdings[0]['quote'].get('time', '-')}｜来源：{holdings[0]['quote'].get('source', '-')}")
    w("> 本表为计算结果，不构成投资建议。")
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser(description="持仓分析计算器")
    p.add_argument("csv", type=Path, help="持仓 CSV 路径")
    p.add_argument("--factor", default="", help='因子归类，如 "601138=AI算力,300750=新能源"')
    p.add_argument("--scenario", action="append", default=[], help='情景，如 "悲观:588200=-20,601138=-15"')
    p.add_argument("--trim", help="要做减仓测算的代码")
    p.add_argument("--trim-target", type=float, default=45.0, help="目标因子敞口百分比，默认 45")
    p.add_argument("--markdown", action="store_true", help="输出 markdown（默认即 markdown）")
    args = p.parse_args()

    holdings = enrich(load_holdings(args.csv), parse_kv(args.factor))
    scenarios = [parse_scenario(s) for s in args.scenario]
    if not scenarios:
        scenarios = [("中性：横盘震荡", {})]
    print(render(holdings, totals(holdings), scenarios, args.trim, args.trim_target))
    return 0


if __name__ == "__main__":
    sys.exit(main())
