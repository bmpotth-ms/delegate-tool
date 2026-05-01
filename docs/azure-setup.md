# Azure Setup Guide — Exec Chat Mirror

This document explains how to provision the required Azure resources manually (portal or `az` CLI).
Alternatively, run `python scripts/bootstrap_app_registration.py` to do this automatically.

---

## Prerequisites

- A **Global Administrator** or **Application Administrator** account in the target tenant.
- Azure CLI installed (`az --version`) — optional if using the portal.

---

## Step 1 — Create the App Registration

### Azure Portal
1. Go to **Azure Portal → Microsoft Entra ID → App registrations → New registration**.
2. Name: `ExecChatMirror`
3. Supported account types: **Accounts in this organizational directory only (single tenant)**
4. Redirect URI: leave blank (daemon app, no user sign-in).
5. Click **Register**.
6. Note the **Application (client) ID** and **Directory (tenant) ID** from the Overview page.

### az CLI
```bash
az ad app create \
  --display-name "ExecChatMirror" \
  --sign-in-audience "AzureADMyOrg"
```

---

## Step 2 — Add API Permissions

### Azure Portal
1. Open the app → **API permissions → Add a permission → Microsoft Graph → Application permissions**.
2. Add the following permissions:
   | Permission | Type | Purpose |
   |---|---|---|
   | `Chat.Read.All` | Application | Read all Teams chats for any user |
   | `Mail.Send` | Application | Send email summaries to the EA |
   | `User.Read.All` | Application | Resolve UPNs to user object IDs |
3. Click **Grant admin consent for \<tenant\>** and confirm.

### az CLI
```bash
APP_ID="<your-app-client-id>"

# Chat.Read.All
az ad app permission add --id $APP_ID \
  --api 00000003-0000-0000-c000-000000000000 \
  --api-permissions 6b7d71aa-70aa-4810-a8d9-5d9fb2830017=Role

# Mail.Send
az ad app permission add --id $APP_ID \
  --api 00000003-0000-0000-c000-000000000000 \
  --api-permissions b633e1c5-b582-4048-a93e-9f11b44c7e96=Role

# User.Read.All
az ad app permission add --id $APP_ID \
  --api 00000003-0000-0000-c000-000000000000 \
  --api-permissions df021288-bdef-4463-88db-98f22de89214=Role

# Grant admin consent
az ad app permission admin-consent --id $APP_ID
```

---

## Step 3 — Create a Client Secret

### Azure Portal
1. Open the app → **Certificates & secrets → New client secret**.
2. Description: `ExecChatMirror-secret`, Expiry: **12 months**.
3. Click **Add** and **copy the secret value immediately** (it is shown only once).

### az CLI
```bash
az ad app credential reset \
  --id $APP_ID \
  --years 1 \
  --display-name "ExecChatMirror-secret"
```

---

## Step 4 — Configure .env

Copy `.env.example` to `.env` and fill in the values:

```
TENANT_ID=<Directory (tenant) ID>
CLIENT_ID=<Application (client) ID>
CLIENT_SECRET=<secret value from step 3>
EXECUTIVE_UPN=exec@contoso.com
EA_UPN=assistant@contoso.com
POLL_INTERVAL_SECONDS=60
STATE_DIR=./state
```

---

## Step 5 — Install dependencies and test

```bash
uv sync
uv run mirror --once --log-level DEBUG
```

---

## Deploying to a new tenant

1. Clone the repository.
2. Run `uv sync`.
3. Run `python scripts/bootstrap_app_registration.py` (admin login required) — this creates the app registration, grants admin consent, and writes `.env` automatically.
4. Set `EXECUTIVE_UPN` and `EA_UPN` in `.env`.
5. Run `uv run mirror`.

---

## Security notes

- **Never commit `.env`** to source control. It is in `.gitignore`.
- Rotate the client secret before its expiry (set a calendar reminder).
- For production, replace `CLIENT_SECRET` with a managed identity or certificate (`CertificateCredential`) — see `docs/future-work.md`.