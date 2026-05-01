# Future Work & Roadmap

This document tracks deferred features and the planned evolution of Exec Chat Mirror toward a full Microsoft Teams App.

---

## Phase 2 — Outlook / Office 365 Email Mirroring

- [ ] **Exchange Transport Rule** (tenant admin): BCC the EA on all mail delivered to the Exec — zero latency, no code, uses Microsoft's native mail-flow.
- [ ] **Graph-based fallback**: Poll `GET /users/{exec}/mailFolders/inbox/messages` (delta link for efficiency) and forward new emails to EA via `Mail.Send`.
- [ ] **Shared mailbox option**: Provision a shared mailbox both Exec and EA can access; route executive mail there via transport rule.
- [ ] **Calendar delegation**: Outlook native delegate access for meetings and calendar. Document setup in `docs/azure-setup.md`.

---

## Phase 3 — Real-Time Delivery (Webhooks)

- [ ] Replace polling with **Microsoft Graph change notifications** (webhooks) on `/users/{exec}/chats/getAllMessages`.
- [ ] Add an HTTPS endpoint (Azure Function HTTP trigger or FastAPI app) to receive notifications.
- [ ] Handle **lifecycle notifications** and subscription renewal (max 60-day subscription lifetime).
- [ ] Use **rich notifications with resource data** (`includeResourceData=true`) to avoid a second Graph call per event.

---

## Phase 4 — Teams App Packaging

- [ ] Author a Teams App manifest (`manifest.json`) declaring the bot/service.
- [ ] Integrate the **Bot Framework SDK** so the service can post directly into Teams chats as a bot (bypasses RSC limitations on `ChatMessage.Send`).
- [ ] Add **Resource-Specific Consent (RSC)** permissions so the app is explicitly authorized per chat/team without tenant-wide `Chat.Read.All`.
- [ ] Publish to the organisation's **Teams App Catalog** (sideload or via Teams admin center).
- [ ] Add a **configuration tab** (React/Teams Toolkit) where the Exec can self-enroll and choose their EA without admin involvement.

---

## Phase 5 — Multi Exec/EA Mappings

- [ ] Replace single-pair env vars with a **YAML/JSON mapping config** (e.g., `config/pairs.yaml`).
- [ ] Support N exec→EA relationships concurrently (one poll loop, one cursor file per exec).
- [ ] Add UI/CLI to add/remove pairs without editing raw config files.

---

## Phase 6 — Production Hardening

- [ ] Replace `ClientSecretCredential` with `CertificateCredential` or **Managed Identity** (when running in Azure).
- [ ] Move secrets from `.env` to **Azure Key Vault**; use `DefaultAzureCredential` chain.
- [ ] Move cursor state from local JSON files to **Azure Table Storage** or **Cosmos DB** (swap `JsonStateStore` for a `TableStateStore` implementing the same interface).
- [ ] Package as an **Azure Function** (timer trigger for polling, HTTP trigger for webhook receiver).
- [ ] Add **Azure Monitor / Application Insights** logging integration.
- [ ] Add **secret rotation alerting** (send an email/Teams message 30 days before client secret expiry).
- [ ] Implement structured unit tests (pytest) covering `chat_reader`, `state`, and `mirror_service` with mocked Graph responses.

---

## Known Limitations (current v1)

| Limitation | Notes |
|---|---|
| Teams chat names show the chat ID, not the display name | `getAllMessages` doesn't return `chat.topic`; a follow-up `GET /chats/{id}` would resolve it (adds latency/quota) |
| Self-messages are skipped by sender object ID, not UPN | If the exec's object ID changes (rare) the filter may miss a cycle |
| No dedup on delivery failure retry | If the process crashes mid-cycle, some messages may be re-sent on the next run |
| Client secret expires after 12 months | Calendar reminder recommended; Phase 6 replaces with cert/managed identity |