#!/usr/bin/env python3
"""Send email using the configured SMTP account."""

from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable


DEFAULT_SMTP_SERVER = "smtp.163.com"
DEFAULT_SMTP_PORT = 465
DEFAULT_SMTP_USE_SSL = True
DEFAULT_SENDER = "tsabzkz@163.com"
DEFAULT_RECIPIENT = "578274213@qq.com"
LOCAL_CONFIG_PATH = Path(__file__).with_name("config.local.json")
ENV_OVERRIDES = {
    "smtp_server": "SMTP_SERVER",
    "smtp_port": "SMTP_PORT",
    "smtp_use_ssl": "SMTP_USE_SSL",
    "sender": "SMTP_SENDER",
    "default_recipient": "SMTP_DEFAULT_RECIPIENT",
}


@dataclass(frozen=True)
class MailConfig:
    smtp_server: str
    smtp_port: int
    smtp_use_ssl: bool
    sender: str
    auth_code: str | None
    default_recipient: str


def _load_local_config() -> dict[str, object]:
    if not LOCAL_CONFIG_PATH.exists():
        return {}

    with LOCAL_CONFIG_PATH.open("r", encoding="utf-8") as config_file:
        loaded = json.load(config_file)

    if not isinstance(loaded, dict):
        raise ValueError(f"{LOCAL_CONFIG_PATH} must contain a JSON object")

    return loaded


def _bool_from_value(value: object, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def load_config() -> MailConfig:
    local_config = _load_local_config()

    def get_value(name: str, default: object | None = None) -> object | None:
        env_name = ENV_OVERRIDES.get(name, name.upper())
        return os.environ.get(env_name) or local_config.get(name) or default

    return MailConfig(
        smtp_server=str(get_value("smtp_server", DEFAULT_SMTP_SERVER)),
        smtp_port=int(get_value("smtp_port", DEFAULT_SMTP_PORT)),
        smtp_use_ssl=_bool_from_value(
            get_value("smtp_use_ssl", DEFAULT_SMTP_USE_SSL),
            DEFAULT_SMTP_USE_SSL,
        ),
        sender=str(get_value("sender", DEFAULT_SENDER)),
        auth_code=(
            os.environ.get("SMTP_AUTH_CODE")
            or str(local_config.get("smtp_auth_code") or "").strip()
            or None
        ),
        default_recipient=str(get_value("default_recipient", DEFAULT_RECIPIENT)),
    )


def _split_addresses(values: Iterable[str] | None) -> list[str]:
    addresses: list[str] = []
    for value in values or []:
        addresses.extend(
            address.strip()
            for address in value.replace(";", ",").split(",")
            if address.strip()
        )
    return addresses


def _read_body(args: argparse.Namespace) -> str:
    if args.body_file:
        return Path(args.body_file).read_text(encoding=args.encoding)
    if args.body is not None:
        return args.body
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise ValueError("Provide --body, --body-file, or pipe message content on stdin")


def build_message(
    config: MailConfig,
    *,
    to_addresses: list[str],
    cc_addresses: list[str],
    subject: str,
    body: str,
    is_html: bool,
) -> EmailMessage:
    message = EmailMessage()
    message["From"] = config.sender
    message["To"] = ", ".join(to_addresses)
    if cc_addresses:
        message["Cc"] = ", ".join(cc_addresses)
    message["Subject"] = subject

    if is_html:
        message.set_content("This message contains HTML content.")
        message.add_alternative(body, subtype="html")
    else:
        message.set_content(body)

    return message


def send_message(
    config: MailConfig,
    message: EmailMessage,
    recipients: list[str],
) -> None:
    if not config.auth_code:
        raise ValueError(
            "Missing SMTP authorization code. Set SMTP_AUTH_CODE or create "
            f"{LOCAL_CONFIG_PATH}."
        )

    if config.smtp_use_ssl:
        with smtplib.SMTP_SSL(config.smtp_server, config.smtp_port) as smtp:
            smtp.login(config.sender, config.auth_code)
            smtp.send_message(message, from_addr=config.sender, to_addrs=recipients)
        return

    with smtplib.SMTP(config.smtp_server, config.smtp_port) as smtp:
        smtp.starttls()
        smtp.login(config.sender, config.auth_code)
        smtp.send_message(message, from_addr=config.sender, to_addrs=recipients)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send email through SMTP.")
    parser.add_argument("--to", action="append", help="Recipient address list")
    parser.add_argument("--cc", action="append", help="Cc address list")
    parser.add_argument("--bcc", action="append", help="Bcc address list")
    parser.add_argument("--subject", required=True, help="Email subject")
    parser.add_argument("--body", help="Plain text or HTML message body")
    parser.add_argument("--body-file", help="Path to a UTF-8 message body file")
    parser.add_argument(
        "--encoding",
        default="utf-8",
        help="Encoding for --body-file; defaults to utf-8",
    )
    parser.add_argument(
        "--html",
        action="store_true",
        help="Send body as HTML with a plain-text fallback",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Build the message and print delivery details without sending",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config()
    to_addresses = _split_addresses(args.to) or [config.default_recipient]
    cc_addresses = _split_addresses(args.cc)
    bcc_addresses = _split_addresses(args.bcc)
    recipients = to_addresses + cc_addresses + bcc_addresses

    if not recipients:
        raise ValueError("At least one recipient is required")

    body = _read_body(args)
    message = build_message(
        config,
        to_addresses=to_addresses,
        cc_addresses=cc_addresses,
        subject=args.subject,
        body=body,
        is_html=args.html,
    )

    if args.dry_run:
        print("Dry run: email was not sent.")
        print(f"SMTP server: {config.smtp_server}:{config.smtp_port}")
        print(f"Sender: {config.sender}")
        print(f"To: {', '.join(to_addresses)}")
        if cc_addresses:
            print(f"Cc: {', '.join(cc_addresses)}")
        if bcc_addresses:
            print(f"Bcc: {', '.join(bcc_addresses)}")
        print(f"Subject: {args.subject}")
        return 0

    send_message(config, message, recipients)
    print(f"Sent email to {len(recipients)} recipient(s).")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
