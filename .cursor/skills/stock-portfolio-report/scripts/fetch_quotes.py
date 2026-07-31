#!/usr/bin/env python3
"""抓取 A 股 / ETF / 指数实时行情（腾讯行情接口，新浪接口作为备用）。

用法:
    python3 fetch_quotes.py 300750 601138 588200 --format table
    python3 fetch_quotes.py sh588200 --format json
"""

import argparse
import json
import re
import sys
import urllib.request

GTIMG = "https://qt.gtimg.cn/q={codes}"
SINA = "https://hq.sinajs.cn/list={codes}"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

# 已验证的字段下标（0-based，按 '~' 切分腾讯行情返回值）。
FIELDS = {
    "name": 1,
    "code": 2,
    "price": 3,
    "prev_close": 4,
    "open": 5,
    "time": 30,
    "change": 31,
    "change_pct": 32,
    "high": 33,
    "low": 34,
    "volume_lots": 36,
    "amount_wan": 37,
    "turnover_pct": 38,
    "pe_dynamic": 39,
    "amplitude_pct": 43,
    "float_mcap_yi": 44,
    "total_mcap_yi": 45,
    "pb": 46,
    "limit_up": 47,
    "limit_down": 48,
    "volume_ratio": 49,
    "avg_price": 51,
    "pe_ttm": 52,
    "pe_static": 53,
    "ytd_change_pct": 62,
    "high_52w": 67,
    "low_52w": 68,
}

NUMERIC = set(FIELDS) - {"name", "code", "time"}


def normalize(code: str) -> str:
    """把裸代码补上市场前缀。已带前缀的原样返回。"""
    code = code.strip().lower()
    if code[:2] in ("sh", "sz", "bj"):
        return code
    if not code.isdigit():
        raise ValueError(f"无法识别的代码: {code}")
    if code in ("000001", "000688", "000300", "000905", "000016"):
        return "sh" + code  # 上证系列指数
    if code.startswith("399"):
        return "sz" + code  # 深证系列指数
    head = code[0]
    if head in "56":  # 沪市股票 60x / 68x，沪市 ETF 5xx
        return "sh" + code
    if head in "013":  # 深市股票 00x/30x，深市 ETF 1xx
        return "sz" + code
    if head in "48":  # 北交所
        return "bj" + code
    raise ValueError(f"无法推断市场: {code}")


def _get(url: str, referer: str | None = None) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if referer:
        req.add_header("Referer", referer)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("gbk", errors="replace")


def _to_num(value: str):
    if value in ("", "-"):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def fetch(codes: list[str]) -> list[dict]:
    """返回行情列表。腾讯接口失败时用新浪接口兜底（字段较少）。"""
    normalized = [normalize(c) for c in codes]
    try:
        body = _get(GTIMG.format(codes=",".join(normalized)))
        out = [q for q in (_parse_gtimg(line) for line in body.splitlines()) if q]
        if out:
            return out
    except Exception as exc:  # noqa: BLE001 - 兜底到备用源
        print(f"[warn] 腾讯行情接口失败({exc})，改用新浪接口", file=sys.stderr)
    return _fetch_sina(normalized)


def _parse_gtimg(line: str) -> dict | None:
    match = re.search(r'v_([a-z]{2}\d+)="(.*)";?$', line.strip())
    if not match:
        return None
    parts = match.group(2).split("~")
    if len(parts) < 60:
        return None
    quote: dict = {"symbol": match.group(1), "source": "qt.gtimg.cn"}
    for key, idx in FIELDS.items():
        raw = parts[idx] if idx < len(parts) else ""
        quote[key] = _to_num(raw) if key in NUMERIC else raw.strip()
    ts = quote.get("time") or ""
    if len(ts) == 14:
        quote["time"] = f"{ts[0:4]}-{ts[4:6]}-{ts[6:8]} {ts[8:10]}:{ts[10:12]}:{ts[12:14]}"
    if quote.get("amount_wan") is not None:
        quote["amount_yi"] = round(quote["amount_wan"] / 10000, 2)
    return quote


def _fetch_sina(normalized: list[str]) -> list[dict]:
    body = _get(SINA.format(codes=",".join(normalized)), referer="https://finance.sina.com.cn")
    out = []
    for line in body.splitlines():
        match = re.search(r'hq_str_([a-z]{2}\d+)="(.*)";?$', line.strip())
        if not match or not match.group(2):
            continue
        f = match.group(2).split(",")
        price, prev = _to_num(f[3]), _to_num(f[2])
        out.append(
            {
                "symbol": match.group(1),
                "source": "hq.sinajs.cn",
                "name": f[0],
                "code": match.group(1)[2:],
                "open": _to_num(f[1]),
                "prev_close": prev,
                "price": price,
                "high": _to_num(f[4]),
                "low": _to_num(f[5]),
                "change": round(price - prev, 4) if price and prev else None,
                "change_pct": round((price / prev - 1) * 100, 2) if price and prev else None,
                "time": f"{f[30]} {f[31]}" if len(f) > 31 else "",
            }
        )
    return out


def _fmt(value, digits=2, suffix=""):
    if value is None or value == "":
        return "-"
    if isinstance(value, float):
        return f"{value:,.{digits}f}{suffix}"
    return f"{value}{suffix}"


def print_table(quotes: list[dict]) -> None:
    header = ["名称", "代码", "现价", "涨跌幅", "昨收", "今开", "最高", "最低", "均价", "换手%", "PE动", "总市值(亿)", "52周高", "52周低"]
    rows = [
        [
            q.get("name", "-"),
            q.get("code", "-"),
            _fmt(q.get("price"), 3),
            _fmt(q.get("change_pct"), 2, "%"),
            _fmt(q.get("prev_close"), 3),
            _fmt(q.get("open"), 3),
            _fmt(q.get("high"), 3),
            _fmt(q.get("low"), 3),
            _fmt(q.get("avg_price"), 3),
            _fmt(q.get("turnover_pct")),
            _fmt(q.get("pe_dynamic")),
            _fmt(q.get("total_mcap_yi")),
            _fmt(q.get("high_52w"), 3),
            _fmt(q.get("low_52w"), 3),
        ]
        for q in quotes
    ]
    widths = [max(len(str(r[i])) for r in [header, *rows]) for i in range(len(header))]
    line = "  ".join(h.ljust(w) for h, w in zip(header, widths))
    print(line)
    print("-" * len(line))
    for row in rows:
        print("  ".join(str(c).ljust(w) for c, w in zip(row, widths)))
    if quotes:
        print(f"\n数据时间: {quotes[0].get('time', '-')}  来源: {quotes[0].get('source', '-')}")
        for q in quotes:
            o, h, l, c = q.get("open"), q.get("high"), q.get("low"), q.get("price")
            avg = q.get("avg_price")
            if None in (o, h, l, c) or not avg:
                continue
            note = []
            if abs(c - l) < (h - l) * 0.1 and c > (q.get("prev_close") or 0):
                note.append("收在全天低点附近（高开低走，反弹质量差）")
            if c < avg:
                note.append(f"收盘价低于全天均价 {avg}（当日买入者平均浮亏）")
            if note:
                print(f"  · {q.get('name')}: {'；'.join(note)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="抓取 A 股/ETF/指数实时行情")
    parser.add_argument("codes", nargs="+", help="证券代码，如 300750 601138 588200 或 sh588200")
    parser.add_argument("--format", choices=["table", "json"], default="table")
    args = parser.parse_args()

    try:
        quotes = fetch(args.codes)
    except Exception as exc:  # noqa: BLE001
        print(f"[error] 行情抓取失败: {exc}", file=sys.stderr)
        return 1
    if not quotes:
        print("[error] 未获取到任何行情数据", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps(quotes, ensure_ascii=False, indent=2))
    else:
        print_table(quotes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
