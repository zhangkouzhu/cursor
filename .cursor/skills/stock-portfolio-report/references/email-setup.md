# 邮件发送配置

## 安全须知（先看这条）

**授权码绝不能写进仓库**。本仓库是公开的，任何提交进去的凭据都等同于公开泄露，且 git 历史会永久保留。所有凭据只通过环境变量传入。

如果授权码曾以明文出现在聊天、截图或提交里，建议到邮箱设置里**重新生成一个**，旧的会立即失效。

## 三种配置方式

### 方式一：本地 .env（本机运行，最方便）

```bash
cd .cursor/skills/stock-portfolio-report
cp .env.example .env
# 编辑 .env 填入真实值
```

`.env` 已被根目录 `.gitignore` 忽略。`send_email.py` 会自动读取它，且不会覆盖已存在的同名环境变量。

### 方式二：Cursor 云端 Agent Secrets（云端运行必须用这个）

云端 Agent 每次都是全新的虚拟机，本地 `.env` 不会带过去。到 **Cursor Dashboard > Cloud Agents > Secrets** 添加：

| Secret 名 | 值 |
| --- | --- |
| `SMTP_USER` | 发件邮箱，如 `you@163.com` |
| `SMTP_PASS` | 邮箱授权码 |
| `MAIL_TO` | 默认收件人 |

Secrets 会跨会话保留并作为环境变量注入新的云端 Agent。注意：**公开仓库默认可能禁用 Secret 注入**，需要在设置里显式允许。

### 方式三：临时环境变量（一次性）

```bash
SMTP_USER=you@163.com SMTP_PASS=授权码 MAIL_TO=someone@example.com \
  python3 scripts/send_email.py --html /tmp/report.html --subject "持仓分析"
```

## 各邮箱服务商的授权码怎么拿

| 服务商 | SMTP 主机 | 端口 | 授权码位置 |
| --- | --- | --- | --- |
| 163 / 126 / yeah | `smtp.163.com` / `smtp.126.com` / `smtp.yeah.net` | 465 | 网页版 → 设置 → POP3/SMTP/IMAP → 开启服务并生成授权码 |
| QQ / Foxmail | `smtp.qq.com` | 465 | 网页版 → 设置 → 账号 → POP3/SMTP 服务 → 生成授权码 |
| Gmail | `smtp.gmail.com` | 465 | Google 账号 → 安全性 → 两步验证 → 应用专用密码 |
| 新浪 | `smtp.sina.com.cn` | 465 | 邮箱设置 → 客户端 pop/imap/smtp |
| 阿里云邮 | `smtp.aliyun.com` | 465 | 使用登录密码或独立密码 |

`send_email.py` 会根据 `SMTP_USER` 的域名自动推断主机，上表里的邮箱都不用手填 `SMTP_HOST`。

## 验证与发送

```bash
python3 scripts/send_email.py --check        # 只测配置和登录，不发信
python3 scripts/send_email.py --html /tmp/report.html \
  --subject "持仓深度分析 · 2026-07-31" \
  --to a@example.com --cc b@example.com \
  --attach portfolio/analysis/2026-07-31-深度分析.md
```

## 常见问题

**`535 Error: authentication failed`**：用的是登录密码而不是授权码，或者授权码里有多余空格。163 的授权码是 16 位字母。

**`554 DT:SPM` / 被判垃圾邮件**：163 对含大量链接、纯图片或高频发送的邮件会拦截。本技能生成的报告是纯 HTML 表格，正常不会触发；如果遇到，减少外链数量或降低发送频率。

**收件方收不到**：先检查垃圾邮件文件夹。部分海外邮箱（如 mail.com、outlook）对来自 163 的邮件评分较严，可以把自己的地址加入白名单，或改用同域名的收件地址。

**为什么不用直连对方 MX 服务器发信**：不带认证的直投会被绝大多数邮件服务商拒收——数据中心 IP 无 PTR 记录、无 SPF/DKIM 签名，连接通常在握手阶段就被静默断开。必须通过一个真实邮箱账号的 SMTP 中继发送。
