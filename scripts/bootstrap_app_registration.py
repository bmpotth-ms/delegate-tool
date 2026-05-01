"""Bootstrap script — provisions the Azure AD App Registration for Exec Chat Mirror.

Run once per tenant as a Global Administrator or Application Administrator:

    python scripts/bootstrap_app_registration.py

What this script does:
  1. Opens a device-code login for an admin account.
  2. Creates (or finds an existing) Entra ID App Registration named "ExecChatMirror".
  3. Adds the required Application API permissions:
       - Chat.Read.All
       - Mail.Send
       - User.Read.All
  4. Grants admin consent for those permissions.
  5. Creates a client secret (12-month expiry).
  6. Writes TENANT_ID, CLIENT_ID, CLIENT_SECRET into a local .env file.

Requirements:
  - The logged-in admin must have permission to create app registrations and
    grant admin consent in the target tenant.
  - Dependencies: azure-identity, msgraph-sdk (already in pyproject.toml).
"""

import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from azure.identity import DeviceCodeCredential
from msgraph import GraphServiceClient
from msgraph.generated.models.application import Application
from msgraph.generated.models.password_credential import PasswordCredential
from msgraph.generated.models.required_resource_access import RequiredResourceAccess
from msgraph.generated.models.resource_access import ResourceAccess
from msgraph.generated.models.service_principal import ServicePrincipal
from msgraph.generated.service_principals.item.app_role_assignments.app_role_assignments_request_builder import (
    AppRoleAssignmentsRequestBuilder,
)
from msgraph.generated.models.app_role_assignment import AppRoleAssignment

APP_DISPLAY_NAME = "ExecChatMirror"
ENV_FILE = Path(".env")

# Microsoft Graph service app id (constant across all tenants).
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"

# Application permission IDs within Microsoft Graph.
# These GUIDs are stable across all Azure tenants.
REQUIRED_APP_ROLES = {
    "Chat.Read.All":  "6b7d71aa-70aa-4810-a8d9-5d9fb2830017",
    "Mail.Send":      "b633e1c5-b582-4048-a93e-9f11b44c7e96",
    "User.Read.All":  "df021288-bdef-4463-88db-98f22de89214",
}

def _write_env(tenant_id: str, client_id: str, client_secret: str) -> None:
    """Merge values into .env, preserving any existing lines."""
    lines: list[str] = []
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text().splitlines()

    def _set(key: str, value: str) -> None:
        prefix = f"{key}="
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                lines[i] = f"{key}={value}"
                return
        lines.append(f"{key}={value}")

    _set("TENANT_ID", tenant_id)
    _set("CLIENT_ID", client_id)
    _set("CLIENT_SECRET", client_secret)

    ENV_FILE.write_text("\n".join(lines) + "\n")
    print(f"✅  Written to {ENV_FILE}")

async def main() -> None:
    print("=== Exec Chat Mirror — Azure Bootstrap ===\n")
    print("Sign in with a Global Administrator or Application Administrator account.")
    print("A device code will appear below.\n")

    # Step 1: Admin interactive login.
    credential = DeviceCodeCredential(
        client_id="14d82eec-204b-4c2f-b7e8-296a70dab67e",  # Azure CLI public client — no secret needed
        tenant_id="organizations",
    )
    admin_client = GraphServiceClient(
        credential,
        ["https://graph.microsoft.com/.default"],
    )

    # Resolve the tenant id.
    org = await admin_client.organization.get()
    if not org or not org.value:
        print("ERROR: Could not retrieve organisation details.", file=sys.stderr)
        sys.exit(1)
    tenant_id: str = org.value[0].id  # type: ignore[assignment]
    print(f"\nTenant id: {tenant_id}")

    # Step 2: Create (or find) the app registration.
    existing_apps = await admin_client.applications.get()
    app_obj = None
    if existing_apps and existing_apps.value:
        for a in existing_apps.value:
            if a.display_name == APP_DISPLAY_NAME:
                app_obj = a
                print(f"Found existing app registration: {a.display_name} ({a.app_id})")
                break

    if app_obj is None:
        print(f"Creating app registration '{APP_DISPLAY_NAME}' …")
        new_app = Application()
        new_app.display_name = APP_DISPLAY_NAME
        new_app.sign_in_audience = "AzureADMyOrg"

        # Declare required resource access.
        rra = RequiredResourceAccess()
        rra.resource_app_id = GRAPH_APP_ID
        rra.resource_access = [
            ResourceAccess(id=perm_id, type="Role")
            for perm_id in REQUIRED_APP_ROLES.values()
        ]
        new_app.required_resource_access = [rra]

        app_obj = await admin_client.applications.post(new_app)
        print(f"Created: {app_obj.display_name} (appId={app_obj.app_id})")

    client_id: str = app_obj.app_id  # type: ignore[assignment]
    app_object_id: str = app_obj.id  # type: ignore[assignment]

    # Step 3: Ensure a service principal exists for the app.
    sps = await admin_client.service_principals.get()
    sp_obj = None
    if sps and sps.value:
        for sp in sps.value:
            if sp.app_id == client_id:
                sp_obj = sp
                break

    if sp_obj is None:
        print("Creating service principal …")
        new_sp = ServicePrincipal()
        new_sp.app_id = client_id
        sp_obj = await admin_client.service_principals.post(new_sp)
        print(f"Service principal created: {sp_obj.id}")

    sp_id: str = sp_obj.id  # type: ignore[assignment]

    # Step 4: Grant admin consent for each application permission.
    # Find the Graph service principal in this tenant.
    graph_sps = await admin_client.service_principals.get()
    graph_sp_id: str | None = None
    if graph_sps and graph_sps.value:
        for sp in graph_sps.value:
            if sp.app_id == GRAPH_APP_ID:
                graph_sp_id = sp.id
                break

    if graph_sp_id is None:
        print("WARNING: Could not find Microsoft Graph service principal — admin consent skipped.")
    else:
        print("Granting admin consent for application permissions …")
        for perm_name, perm_id in REQUIRED_APP_ROLES.items():
            try:
                assignment = AppRoleAssignment()
                assignment.principal_id = sp_id
                assignment.resource_id = graph_sp_id
                assignment.app_role_id = perm_id
                await admin_client.service_principals.by_service_principal_id(
                    graph_sp_id
                ).app_role_assigned_to.post(assignment)
                print(f"  ✅  {perm_name}")
            except Exception as exc:
                # Already granted raises a conflict — treat as success.
                if "already exists" in str(exc).lower() or "conflict" in str(exc).lower():
                    print(f"  ℹ️   {perm_name} (already granted)")
                else:
                    print(f"  ⚠️   {perm_name} — {exc}")

    # Step 5: Create a client secret.
    print("\nCreating client secret (12-month expiry) …")
    expiry = datetime.now(timezone.utc) + timedelta(days=365)
    pwd = PasswordCredential()
    pwd.display_name = "ExecChatMirror-secret"
    pwd.end_date_time = expiry

    from msgraph.generated.applications.item.add_password.add_password_post_request_body import (
        AddPasswordPostRequestBody,
    )
    body = AddPasswordPostRequestBody()
    body.password_credential = pwd
    result = await admin_client.applications.by_application_id(app_object_id).add_password.post(body)
    client_secret: str = result.secret_text  # type: ignore[assignment]
    print("Client secret created (expires", expiry.strftime("%Y-%m-%d"), ")")

    # Step 6: Write .env.
    print("\nWriting credentials to .env …")
    _write_env(tenant_id, client_id, client_secret)

    print("\n=== Bootstrap complete ===")
    print(f"  TENANT_ID    = {tenant_id}")
    print(f"  CLIENT_ID    = {client_id}")
    print(f"  CLIENT_SECRET= (written to .env)")
    print("\nNext steps:")
    print("  1. Set EXECUTIVE_UPN and EA_UPN in .env")
    print("  2. Run:  uv run mirror --once")

if __name__ == "__main__":
    asyncio.run(main())