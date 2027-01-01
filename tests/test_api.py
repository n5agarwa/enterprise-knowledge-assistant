from app.main import extract_text, sse
from tests.conftest import upload


def test_health_and_auth(client, alice):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/documents", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/me", headers=alice).json() == {"tenant_id": "acme", "user_id": "alice"}


def test_tenant_document_isolation(client, alice, bob):
    result = upload(client, alice)
    assert result.status_code == 201, result.text
    document = result.json()
    assert document["chunk_count"] >= 1
    assert len(client.get("/api/documents", headers=alice).json()) == 1
    assert client.get("/api/documents", headers=bob).json() == []
    assert client.delete("/api/documents/" + document["id"], headers=bob).status_code == 404
    assert len(client.get("/api/documents", headers=alice).json()) == 1
    assert client.delete("/api/documents/" + document["id"], headers=alice).status_code == 204
    assert client.get("/api/documents", headers=alice).json() == []


def test_conversation_owner_isolation(client, alice, bob):
    c = client.post("/api/conversations", headers=alice, json={"title": "Support"}).json()
    url = "/api/conversations/" + c["id"] + "/messages"
    assert client.get(url, headers=bob).status_code == 404
    assert client.post(url, headers=bob, json={"content": "hello"}).status_code == 404
    assert client.get(url, headers={"X-API-Key": "charlie-secret"}).status_code == 404
    response = client.post(url, headers=alice, json={"content": "What is the policy?"})
    assert response.status_code == 200
    assert "enough information" in response.json()["content"]
    assert len(client.get(url, headers=alice).json()) == 2


def test_grounded_response_sources(client, alice, bob):
    upload(client, alice)
    convo = client.post("/api/conversations", headers=alice, json={"title": "Security"}).json()
    result = client.post(f"/api/conversations/{convo['id']}/messages", headers=alice,
                         json={"content": "When must security incidents be reported?"})
    assert result.status_code == 200, result.text
    answer = result.json()
    assert "[1]" in answer["content"]
    assert answer["sources"][0]["filename"] == "handbook.md"
    assert client.get("/api/documents", headers=bob).json() == []
    assert client.get(f"/api/conversations/{convo['id']}/messages", headers=bob).status_code == 404


def test_streaming_events(client, alice):
    upload(client, alice)
    convo = client.post("/api/conversations", headers=alice, json={"title": "Streaming"}).json()
    with client.stream("POST", f"/api/conversations/{convo['id']}/messages/stream",
                       headers=alice, json={"content": "security incidents reporting"}) as r:
        assert r.status_code == 200
        data = "".join(r.iter_text())
    assert "event: sources" in data
    assert "event: delta" in data
    assert "event: done" in data
    assert len(client.get(f"/api/conversations/{convo['id']}/messages", headers=alice).json()) == 2


def test_file_validation(client, alice):
    assert upload(client, alice, "invalid.exe", b"malware").status_code == 415
    assert upload(client, alice, "empty.txt", b"  \n").status_code == 422
    assert upload(client, alice, "bad.txt", b"\xff\xfe").status_code == 422
    assert upload(client, alice, "huge.md", b"a" * (2 * 1024 * 1024 + 1)).status_code == 413
    assert client.post("/api/conversations", headers=alice, json={"title": ""}).status_code == 422


def test_filename_sanitization(client, alice):
    response = upload(client, alice, "../../handbook.md")
    assert response.status_code == 201
    assert response.json()["filename"] == "handbook.md"


def test_sse_format():
    assert sse("delta", {"text": "hello"}) == 'event: delta\ndata: {"text": "hello"}\n\n'


def test_pdf_bad_bytes():
    from fastapi import HTTPException
    import pytest

    with pytest.raises(HTTPException) as e:
        extract_text("broken.pdf", b"random-not-a-pdf")
    assert e.value.status_code == 422
