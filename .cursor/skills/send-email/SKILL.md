---
name: send-email
description: Send email through the configured 163.com SMTP account. Use when the user asks to send an email, deliver a notification, or test outbound email delivery.
---

# Send Email

This skill sends email through the configured 163.com SMTP account using the
Python standard library script in this directory.

## Default configuration

- SMTP server: `smtp.163.com`
- SMTP port: `465`
- TLS mode: SSL
- Sender: `tsabzkz@163.com`
- Default recipient: `578274213@qq.com`

The SMTP authorization code is a secret. Do not place it in committed files,
chat output, command output, PR descriptions, or logs. Provide it at runtime by
one of these methods:

1. Environment variable: `SMTP_AUTH_CODE`
2. Ignored local config file:
   `.cursor/skills/send-email/config.local.json`

Use `config.example.json` as the shape for the ignored local config file.
Optional non-secret environment overrides are `SMTP_SERVER`, `SMTP_PORT`,
`SMTP_USE_SSL`, `SMTP_SENDER`, and `SMTP_DEFAULT_RECIPIENT`.

## Usage

Send a plain-text email to the default recipient:

```bash
python3 .cursor/skills/send-email/send_email.py \
  --subject "Subject here" \
  --body "Message body here"
```

Send to one or more explicit recipients:

```bash
python3 .cursor/skills/send-email/send_email.py \
  --to "person@example.com,other@example.com" \
  --subject "Subject here" \
  --body-file /path/to/body.txt
```

Preview without sending:

```bash
python3 .cursor/skills/send-email/send_email.py \
  --subject "Test" \
  --body "This is a dry run." \
  --dry-run
```

## Notes

- Prefer `--body-file` for longer content to avoid shell quoting issues.
- Use `--html` only when the body is valid HTML.
- The script prints only non-secret delivery details.
