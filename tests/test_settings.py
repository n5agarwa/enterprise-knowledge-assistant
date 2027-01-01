import pytest

from app.settings import Settings


def test_demo_forbidden_in_production(tmp_path):
    with pytest.raises(ValueError, match="development"):
        Settings(db_path=str(tmp_path / "bad.db"), environment="production", demo_mode=True)


def test_missing_auth_config_forbidden(tmp_path):
    with pytest.raises(ValueError, match="API_KEYS_JSON"):
        Settings(db_path=str(tmp_path / "bad.db"), demo_mode=False, api_keys_json="{}")


def test_document_persists_across_db_instances(tmp_path):
    from app.db import Database
    path = str(tmp_path / "persist.db")
    Database(path).add_document("acme", "guide.txt", ["Travel reimbursement needs receipts."], None)
    found = Database(path).lexical_search("acme", '"travel"')
    assert len(found) == 1
    assert found[0]["filename"] == "guide.txt"
