"""MVP tenant scoping. Production SSO/OIDC is a future milestone."""
from dataclasses import dataclass
import hmac
import json

from fastapi import Header, HTTPException

from .settings import Settings


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    user_id: str


def authenticate(settings: Settings, api_key: str | None) -> Principal:
    configured = json.loads(settings.api_keys_json)
    if api_key:
        for secret, identity in configured.items():
            if hmac.compare_digest(api_key, secret):
                return Principal(identity["tenant_id"], identity["user_id"])
    if settings.demo_mode and not api_key:
        return Principal("local-demo", "local-user")
    raise HTTPException(status_code=401, detail="Missing or invalid API key")


def principal_dependency(settings: Settings):
    def resolve(x_api_key: str | None = Header(default=None)) -> Principal:
        return authenticate(settings, x_api_key)
    return resolve
