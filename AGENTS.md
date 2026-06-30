# AGENTS.md

## Cursor Cloud specific instructions

### What this repo is
A single Python skill, `send-email`, that sends email through a 163.com SMTP
account using only the Python standard library. There are no third-party
dependencies, no build step, and no test framework. The "application" is the
script `.cursor/skills/send-email/send_email.py`.

### Runtime
- Uses the system `python3` (3.12.x) — no virtualenv or package install needed.
- The update script is effectively a no-op (nothing to install); do not add
  package-install steps unless real dependencies are introduced.

### Run / lint / test
- Lint / syntax check: `python3 -m py_compile .cursor/skills/send-email/send_email.py`
- Dry run (no secret required, safe to run anytime):
  `python3 .cursor/skills/send-email/send_email.py --subject "Test" --body "Hi" --dry-run`
- Real send: see usage in `.cursor/skills/send-email/SKILL.md`.

### Sending real email (non-obvious)
- A real send requires the SMTP authorization code, provided via the
  `SMTP_AUTH_CODE` environment variable (preferred in Cloud) or an ignored
  `.cursor/skills/send-email/config.local.json` file. Without it, only
  `--dry-run` works; a real send raises a "Missing SMTP authorization code" error.
- `SMTP_AUTH_CODE` is the 163.com app authorization code, NOT the mailbox login
  password.
- Outbound `smtp.163.com:465` (SSL) is reachable from the Cloud VM, so a real
  send works once `SMTP_AUTH_CODE` is set.
- Default sender is `tsabzkz@163.com` and default recipient is
  `578274213@qq.com`; override recipients with `--to`.
