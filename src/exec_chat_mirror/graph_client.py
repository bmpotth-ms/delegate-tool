"""Factory for an app-only Microsoft Graph client using client credentials."""

from azure.identity import ClientSecretCredential
from msgraph import GraphServiceClient

from .config import Settings


def build_graph_client(settings: Settings) -> GraphServiceClient:
    """Return an app-only GraphServiceClient authenticated via client secret."""
    credential = ClientSecretCredential(
        tenant_id=settings.tenant_id,
        client_id=settings.client_id,
        client_secret=settings.client_secret,
    )
    # App-only scope — permissions are granted via the app registration in Azure AD.
    scopes = ["https://graph.microsoft.com/.default"]
    return GraphServiceClient(credential, scopes)