#!/usr/bin/env python3
"""把 markdown 报告转成邮件可用的 HTML（样式内联，移动端友好）。

用法:
    python3 render_html.py report.md -o report.html
    python3 render_html.py report.md --title "持仓深度分析" -o report.html

邮件客户端（尤其是网页版邮箱）经常剥离 <style> 标签，所以这里把样式内联到
每个标签的 style 属性上，只保留少量 <style> 作为增强。
"""

import argparse
import html as html_lib
import re
import sys
from pathlib import Path

FONT = "-apple-system,BlinkMacSystemFont,'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif"

INLINE = {
    "h1": f"font:600 22px/1.4 {FONT};color:#111;margin:0 0 16px;padding-bottom:10px;border-bottom:2px solid #d92b2b",
    "h2": f"font:600 18px/1.4 {FONT};color:#111;margin:32px 0 12px;padding-left:10px;border-left:4px solid #d92b2b",
    "h3": f"font:600 16px/1.4 {FONT};color:#222;margin:24px 0 10px",
    "h4": f"font:600 15px/1.4 {FONT};color:#333;margin:18px 0 8px",
    "p": f"font:14px/1.75 {FONT};color:#333;margin:0 0 12px",
    "ul": f"font:14px/1.75 {FONT};color:#333;margin:0 0 12px;padding-left:22px",
    "ol": f"font:14px/1.75 {FONT};color:#333;margin:0 0 12px;padding-left:22px",
    "li": "margin:0 0 6px",
    "table": f"border-collapse:collapse;width:100%;margin:0 0 16px;font:13px/1.5 {FONT}",
    "th": "border:1px solid #e0e0e0;background:#f5f6f7;padding:7px 8px;text-align:left;color:#111;font-weight:600;white-space:nowrap",
    "td": "border:1px solid #e0e0e0;padding:7px 8px;color:#333;vertical-align:top",
    "blockquote": f"margin:0 0 14px;padding:10px 14px;background:#fafafa;border-left:3px solid #ccc;font:13px/1.7 {FONT};color:#666",
    "strong": "color:#111;font-weight:600",
    "code": "background:#f2f3f5;border-radius:3px;padding:1px 5px;font-family:SFMono-Regular,Consolas,monospace;font-size:13px;color:#c7254e",
    "pre": "background:#f7f7f8;border:1px solid #e5e5e5;border-radius:4px;padding:12px;overflow-x:auto;font-size:12px;line-height:1.6",
    "hr": "border:0;border-top:1px solid #e5e5e5;margin:26px 0",
    "a": "color:#1a6fd4;text-decoration:none",
}

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
  body{{margin:0;padding:0;background:#eef0f2;-webkit-text-size-adjust:100%}}
  .wrap{{max-width:820px;margin:0 auto;padding:18px}}
  .card{{background:#fff;border-radius:8px;padding:24px 22px}}
  td,th{{word-break:break-word}}
  @media (max-width:600px){{
    .wrap{{padding:8px}} .card{{padding:16px 12px;border-radius:6px}}
    table{{font-size:11.5px!important}} th,td{{padding:5px 4px!important;white-space:normal!important}}
  }}
</style>
</head>
<body style="margin:0;padding:0;background:#eef0f2">
<div class="wrap" style="max-width:820px;margin:0 auto;padding:18px">
<div class="card" style="background:#fff;border-radius:8px;padding:24px 22px">
{body}
<div style="margin-top:28px;padding-top:14px;border-top:1px solid #eee;font:12px/1.7 {font};color:#999">
本邮件由 Cursor Agent 自动生成并发送 · {footer}<br>
内容基于公开信息与持仓数据的分析记录，不构成任何投资建议。
</div>
</div>
</div>
</body>
</html>
"""


def md_to_html(text: str) -> str:
    try:
        import markdown

        return markdown.markdown(
            text, extensions=["tables", "fenced_code", "sane_lists", "toc"], output_format="html5"
        )
    except ImportError:
        print("[warn] 未安装 markdown 包，使用内置简易转换器（pip install markdown 可获得更好效果）", file=sys.stderr)
        return _fallback(text)


def _inline_md(line: str) -> str:
    line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", line)
    line = re.sub(r"`(.+?)`", r"<code>\1</code>", line)
    return re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', line)


def _fallback(text: str) -> str:
    out, table = [], []

    def flush_table():
        if not table:
            return
        rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table]
        body = [r for r in rows[1:] if not re.fullmatch(r"[:\-\s|]+", "|".join(r))]
        out.append("<table><thead><tr>" + "".join(f"<th>{_inline_md(c)}</th>" for c in rows[0]) + "</tr></thead><tbody>")
        for row in body:
            out.append("<tr>" + "".join(f"<td>{_inline_md(c)}</td>" for c in row) + "</tr>")
        out.append("</tbody></table>")
        table.clear()

    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("|"):
            table.append(line)
            continue
        flush_table()
        if not line.strip():
            continue
        if match := re.match(r"^(#{1,4})\s+(.*)", line):
            level = len(match.group(1))
            out.append(f"<h{level}>{_inline_md(match.group(2))}</h{level}>")
        elif re.match(r"^[-*]\s+", line):
            out.append(f"<ul><li>{_inline_md(re.sub(r'^[-*]\s+', '', line))}</li></ul>")
        elif re.match(r"^\d+\.\s+", line):
            out.append(f"<ol><li>{_inline_md(re.sub(r'^\d+\.\s+', '', line))}</li></ol>")
        elif line.startswith(">"):
            out.append(f"<blockquote>{_inline_md(line.lstrip('> '))}</blockquote>")
        elif re.fullmatch(r"-{3,}", line.strip()):
            out.append("<hr>")
        else:
            out.append(f"<p>{_inline_md(line)}</p>")
    flush_table()
    return "\n".join(out)


def apply_inline_styles(body: str) -> str:
    for tag, style in INLINE.items():
        body = re.sub(
            rf"<{tag}(\s[^>]*)?>",
            lambda m, s=style: f"<{m.group(0)[1:-1].split()[0]}"
            + (m.group(1) or "")
            + f' style="{s}">',
            body,
        )
    return body


def main() -> int:
    p = argparse.ArgumentParser(description="markdown 报告 -> 邮件 HTML")
    p.add_argument("markdown_file", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--title", default=None)
    args = p.parse_args()

    text = args.markdown_file.read_text(encoding="utf-8")
    title = args.title or next(
        (l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("# ")), args.markdown_file.stem
    )
    body = apply_inline_styles(md_to_html(text))
    args.output.write_text(
        TEMPLATE.format(title=html_lib.escape(title), body=body, font=FONT, footer=title),
        encoding="utf-8",
    )
    print(f"已生成 {args.output}（{args.output.stat().st_size / 1024:.1f} KB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
