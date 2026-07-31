#!/usr/bin/env python3
"""发送 HTML 报告邮件（SMTP）。凭据只从环境变量或未纳入版本控制的 .env 读取。

用法:
    python3 send_email.py --check
    python3 send_email.py --html report.html --subject "持仓深度分析 · 2026-07-31"
    python3 send_email.py --html report.html --to a@b.com --cc c@d.com --attach report.md

环境变量（可写在技能目录下的 .env，该文件已被 .gitignore 忽略）:
    SMTP_USER   发件邮箱，如 you@163.com（必填）
    SMTP_PASS   SMTP 授权码，不是登录密码（必填）
    SMTP_HOST   默认按发件邮箱域名自动推断
    SMTP_PORT   默认 465（SSL）
    MAIL_TO     默认收件人，多个用逗号分隔
    MAIL_FROM_NAME  发件人显示名，默认「持仓助手」
"""

import argparse
import os
import smtplib
import ssl
import sys
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path

# 常见邮箱服务商的 SMTP 主机（SSL 端口均为 465）
SMTP_HOSTS = {
    "163.com": "smtp.163.com",
    "126.com": "smtp.126.com",
    "yeah.net": "smtp.yeah.net",
    "qq.com": "smtp.qq.com",
    "foxmail.com": "smtp.qq.com",
    "gmail.com": "smtp.gmail.com",
    "outlook.com": "smtp-mail.outlook.com",
    "hotmail.com": "smtp-mail.outlook.com",
    "sina.com": "smtp.sina.com.cn",
    "aliyun.com": "smtp.aliyun.com",
}


def load_dotenv() -> None:
    """加载技能目录下的 .env（不覆盖已存在的环境变量）。"""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def config() -> dict:
    load_dotenv()
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    domain = user.split("@")[-1].lower() if "@" in user else ""
    return {
        "user": user,
        "password": password,
        "host": os.environ.get("SMTP_HOST", "").strip() or SMTP_HOSTS.get(domain, ""),
        "port": int(os.environ.get("SMTP_PORT", "465")),
        "to": os.environ.get("MAIL_TO", "").strip(),
        "from_name": os.environ.get("MAIL_FROM_NAME", "持仓助手").strip(),
    }


def check(cfg: dict) -> int:
    problems = []
    if not cfg["user"]:
        problems.append("缺少 SMTP_USER")
    if not cfg["password"]:
        problems.append("缺少 SMTP_PASS（163/QQ 邮箱要用授权码，不是登录密码）")
    if not cfg["host"]:
        problems.append("无法推断 SMTP_HOST，请显式设置")
    if problems:
        print("配置不完整：")
        for item in problems:
            print(f"  · {item}")
        print("\n配置方式见 references/email-setup.md")
        return 1

    print(f"发件账号: {cfg['user']}")
    print(f"SMTP 服务器: {cfg['host']}:{cfg['port']} (SSL)")
    print(f"默认收件人: {cfg['to'] or '(未设置 MAIL_TO，发送时需用 --to 指定)'}")
    try:
        with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=25, context=ssl.create_default_context()) as smtp:
            smtp.ehlo()
            smtp.login(cfg["user"], cfg["password"])
        print("登录测试: 成功")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"登录测试: 失败 -> {type(exc).__name__}: {exc}")
        return 1


def build(cfg: dict, subject: str, html: str, to: list[str], cc: list[str], attachments: list[Path]) -> MIMEMultipart:
    msg = MIMEMultipart("mixed")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = formataddr((str(Header(cfg["from_name"], "utf-8")), cfg["user"]))
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=cfg["user"].split("@")[-1])

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText("本邮件为 HTML 格式的持仓分析报告，请用支持 HTML 的客户端查看。", "plain", "utf-8"))
    alt.attach(MIMEText(html, "html", "utf-8"))
    msg.attach(alt)

    for path in attachments:
        if not path.exists():
            print(f"[warn] 附件不存在，已跳过: {path}", file=sys.stderr)
            continue
        part = MIMEApplication(path.read_bytes())
        part.add_header("Content-Disposition", "attachment", filename=str(Header(path.name, "utf-8")))
        msg.attach(part)
    return msg


def main() -> int:
    p = argparse.ArgumentParser(description="发送 HTML 报告邮件")
    p.add_argument("--html", type=Path, help="HTML 正文文件")
    p.add_argument("--subject", default="持仓分析报告")
    p.add_argument("--to", default="", help="收件人，逗号分隔；默认取 MAIL_TO")
    p.add_argument("--cc", default="", help="抄送，逗号分隔")
    p.add_argument("--attach", action="append", default=[], type=Path, help="附件，可重复")
    p.add_argument("--check", action="store_true", help="只检查配置与登录，不发送")
    args = p.parse_args()

    cfg = config()
    if args.check:
        return check(cfg)

    if not args.html:
        p.error("发送时必须提供 --html")
    if not cfg["user"] or not cfg["password"]:
        print("[error] 未配置 SMTP_USER / SMTP_PASS，先运行 --check 查看配置方式", file=sys.stderr)
        return 1

    to = [a.strip() for a in (args.to or cfg["to"]).split(",") if a.strip()]
    cc = [a.strip() for a in args.cc.split(",") if a.strip()]
    if not to:
        print("[error] 没有收件人：用 --to 指定或设置 MAIL_TO", file=sys.stderr)
        return 1

    msg = build(cfg, args.subject, args.html.read_text(encoding="utf-8"), to, cc, args.attach)
    try:
        with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=40, context=ssl.create_default_context()) as smtp:
            smtp.ehlo()
            smtp.login(cfg["user"], cfg["password"])
            refused = smtp.sendmail(cfg["user"], to + cc, msg.as_string())
    except Exception as exc:  # noqa: BLE001
        print(f"[error] 发送失败: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if refused:
        print(f"[warn] 部分收件人被拒: {refused}", file=sys.stderr)
    print(f"已发送「{args.subject}」-> {', '.join(to)}" + (f"（抄送 {', '.join(cc)}）" if cc else ""))
    if args.attach:
        print(f"附件: {', '.join(a.name for a in args.attach if a.exists())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
