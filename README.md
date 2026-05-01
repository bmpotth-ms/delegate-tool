# Exec Chat Mirror

A Microsoft Graph API tool that mirrors all Microsoft Teams chat messages received by an **Executive** to their **Executive Assistant (EA)** as formatted email summaries — ensuring the EA is always in the loop.

Managed with [uv](https://docs.astral.sh/uv/) · Python 3.10+ · Microsoft Graph SDK

---

## How it works

1. The service authenticates to Microsoft Graph using **app-only (client credentials)** auth.
2. It polls `GET /users/{exec}/chats/getAllMessages` for new Teams messages sent to the Executive.
3. Each new message is formatted as an HTML email and delivered to the EA's Outlook mailbox via `Mail.Send`.
4. A local cursor file tracks progress so no message is delivered twice.

```
[Teams chat → Exec]  ──Graph API──▶  [Exec Chat Mirror]  ──Mail.Send──▶  [EA's Outlook]
```

---

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (`pip install uv` or see https://docs.astral.sh/uv/getting-started/installation/)
- A Microsoft 365 tenant where you have **Global Admin** or **Application Admin** rights (for first-time setup)

---

## Quick start

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd graphapitesting
uv sync
```

### 2. Provision Azure resources (first time per tenant)

Run the interactive bootstrap script as a tenant admin:

```bash
python scripts/bootstrap_app_registration.py
```

This will:
- Create an Entra ID App Registration named `ExecChatMirror`
- Add and admin-consent the required Graph permissions (`Chat.Read.All`, `Mail.Send`, `User.Read.All`)
- Generate a client secret and write `TENANT_ID`, `CLIENT_ID`, `CLIENT_SECRET` to `.env`

See [`docs/azure-setup.md`](docs/azure-setup.md) for the manual portal / `az` CLI equivalent steps.

### 3. Configure the exec/EA pair

Edit `.env` (created by the bootstrap, or copy from `.env.example`):

```
EXECUTIVE_UPN=exec@contoso.com
EA_UPN=assistant@contoso.com
POLL_INTERVAL_SECONDS=60
STATE_DIR=./state
```

### 4. Run

**Single pass** (useful for testing or cron):
```bash
uv run mirror --once
```

**Continuous poll loop**:
```bash
uv run mirror
```

**Debug logging**:
```bash
uv run mirror --log-level DEBUG
```

---

## Deploying to a new tenant

1. Clone the repository.
2. `uv sync`
3. `python scripts/bootstrap_app_registration.py` (admin login via device code)
4. Set `EXECUTIVE_UPN` and `EA_UPN` in `.env`
5. `uv run mirror`

All tenant-specific values are in `.env` — no code changes required.

---

## Project structure

```
graphapitesting/
├── graphtutorial/                 # Original Graph SDK tutorial (reference)
├── src/exec_chat_mirror/
│   ├── config.py                  # Env var loader (pydantic-settings)
│   ├── graph_client.py            # App-only GraphServiceClient factory
│   ├── chat_reader.py             # Reads Exec's Teams chat messages
│   ├── state.py                   # JSON cursor store (tracks last message)
│   ├── delivery/
│   │   ├── base.py                # DeliveryChannel ABC
│   │   └── email_summary.py       # Sends formatted HTML email to EA
│   ├── mirror_service.py          # Orchestrates reader + delivery
│   └── cli.py                     # `mirror` and `bootstrap` entry points
├── scripts/
│   └── bootstrap_app_registration.py   # Provisions Azure AD app (run once)
├── docs/
│   ├── azure-setup.md             # Manual setup guide (portal + az CLI)
│   └── future-work.md             # Roadmap: email mirroring, Teams App, webhooks
├── pyproject.toml                 # uv project + dependencies
├── .env.example                   # Configuration template
└── .gitignore
```

---

## Required Azure AD permissions

| Permission | Type | Purpose |
|---|---|---|
| `Chat.Read.All` | Application | Read all Teams chats for the Executive |
| `Mail.Send` | Application | Send email summaries to the EA |
| `User.Read.All` | Application | Resolve user UPNs to object IDs |

All permissions are **Application** type (admin-consented, no user sign-in required at runtime).

---

## Roadmap

See [`docs/future-work.md`](docs/future-work.md) for the full roadmap, including:

- **Phase 2** — Outlook / Office 365 email mirroring
- **Phase 3** — Real-time delivery via Graph webhooks (change notifications)
- **Phase 4** — Repackage as a Microsoft Teams App with Bot Framework integration
- **Phase 5** — Multi exec→EA pair support
- **Phase 6** — Production hardening (Key Vault, managed identity, Azure Function deployment)

---

## Original Graph Tutorial

The [`graphtutorial/`](graphtutorial/) directory contains the original Microsoft Graph SDK Python tutorial (device-code auth, inbox listing, send mail). It is kept as a reference and is independent of the mirror service.

To run it:
```bash
cd graphtutorial
pip install -r requirements.txt
python main.py

---

## Documentation and Links

[Graph API Explorer](https://developer.microsoft.com/en-us/graph/graph-explorer)