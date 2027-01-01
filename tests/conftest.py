import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings


class FakeResponder:
    def stream(self, messages, sources):
        if sources:
            yield "Based on the supplied handbook [1], "
            yield sources[0]["content"][:120]
        else:
            yield "I don't have enough information in the supplied documents."


@pytest.fixture
def fixture_app(tmp_path):
    settings = Settings(
        db_path=str(tmp_path / "test.db"),
        demo_mode=False,
        api_keys_json='{"alice-secret":{"tenant_id":"acme","user_id":"alice"},'
                      '"bob-secret":{"tenant_id":"other","user_id":"bob"},'
                      '"charlie-secret":{"tenant_id":"acme","user_id":"charlie"}}',
    )
    return create_app(settings, responder=FakeResponder())


@pytest.fixture
def client(fixture_app):
    return TestClient(fixture_app)


@pytest.fixture
def alice():
    return {"X-API-Key": "alice-secret"}


@pytest.fixture
def bob():
    return {"X-API-Key": "bob-secret"}


def upload(client, auth, name="handbook.md", content=b"Security incidents must be reported within 30 minutes of discovery."):
    return client.post("/api/documents", headers=auth,
                       files={"file": (name, content, "text/plain")})
