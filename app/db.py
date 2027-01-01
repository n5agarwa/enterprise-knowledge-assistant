"""SQLite repository with tenant-aware access in every query."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3
from uuid import uuid4


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, filename: str):
        self.filename = filename
        with self.connect() as conn:
            conn.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL,
                    filename TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_docs_tenant ON documents(tenant_id);
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id TEXT NOT NULL REFERENCES documents(id),
                    tenant_id TEXT NOT NULL, chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL, embedding TEXT,
                    UNIQUE(document_id, chunk_index)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_tenant ON chunks(tenant_id);
                CREATE VIRTUAL TABLE IF NOT EXISTS chunk_search USING fts5(content, content='chunks', content_rowid='id');
                CREATE TRIGGER IF NOT EXISTS chunks_insert AFTER INSERT ON chunks BEGIN
                    INSERT INTO chunk_search(rowid, content) VALUES (new.id, new.content);
                END;
                CREATE TRIGGER IF NOT EXISTS chunks_delete AFTER DELETE ON chunks BEGIN
                    INSERT INTO chunk_search(chunk_search, rowid, content)
                    VALUES ('delete', old.id, old.content);
                END;
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL,
                    user_id TEXT NOT NULL, title TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_conversation_owner
                  ON conversations(tenant_id, user_id, created_at);
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL
                      REFERENCES conversations(id), role TEXT NOT NULL,
                    content TEXT NOT NULL, created_at TEXT NOT NULL,
                    sources TEXT NOT NULL DEFAULT '[]'
                );
                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                  ON messages(conversation_id, created_at);
            """)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.filename, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def add_document(self, tenant: str, filename: str, contents: list[str],
                     embeddings: list[list[float]] | None) -> dict:
        document_id = str(uuid4())
        created_at = utcnow()
        with self.connect() as db:
            db.execute("INSERT INTO documents VALUES (?, ?, ?, ?)",
                       (document_id, tenant, filename, created_at))
            for i, chunk in enumerate(contents):
                emb = json.dumps(embeddings[i]) if embeddings else None
                db.execute("""INSERT INTO chunks
                    (document_id, tenant_id, chunk_index, content, embedding)
                    VALUES (?, ?, ?, ?, ?)""", (document_id, tenant, i, chunk, emb))
        return {"id": document_id, "filename": filename,
                "chunk_count": len(contents), "created_at": created_at}

    def list_documents(self, tenant: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("""SELECT d.id, d.filename, d.created_at,
                  COUNT(c.id) AS chunk_count
                  FROM documents d LEFT JOIN chunks c ON d.id = c.document_id
                  WHERE d.tenant_id=? GROUP BY d.id
                  ORDER BY d.created_at DESC""", (tenant,)).fetchall()
            return [dict(row) for row in rows]

    def delete_document(self, tenant: str, document_id: str) -> bool:
        with self.connect() as db:
            result = db.execute("SELECT id FROM documents WHERE id=? AND tenant_id=?",
                                (document_id, tenant)).fetchone()
            if not result:
                return False
            db.execute("DELETE FROM chunks WHERE document_id=? AND tenant_id=?",
                       (document_id, tenant))
            db.execute("DELETE FROM documents WHERE id=? AND tenant_id=?", (document_id, tenant))
        return True

    def lexical_search(self, tenant: str, expression: str, limit: int = 10) -> list[dict]:
        if not expression:
            return []
        with self.connect() as db:
            rows = db.execute("""SELECT c.id, c.document_id, c.chunk_index,
                  c.content, d.filename, bm25(chunk_search) AS score
                  FROM chunk_search JOIN chunks c ON c.id = chunk_search.rowid
                  JOIN documents d ON d.id=c.document_id
                  WHERE chunk_search MATCH ? AND c.tenant_id=?
                  ORDER BY score LIMIT ?""", (expression, tenant, limit)).fetchall()
            return [dict(row) for row in rows]

    def vector_candidates(self, tenant: str, limit: int = 2000) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("""SELECT c.id, c.document_id, c.chunk_index,
                  c.content, c.embedding, d.filename
                  FROM chunks c JOIN documents d ON c.document_id=d.id
                  WHERE c.tenant_id=? AND c.embedding IS NOT NULL LIMIT ?""",
                              (tenant, limit)).fetchall()
            return [dict(row) for row in rows]

    def create_conversation(self, tenant: str, user: str, title: str) -> dict:
        row = {"id": str(uuid4()), "title": title, "created_at": utcnow()}
        with self.connect() as db:
            db.execute("INSERT INTO conversations VALUES (?, ?, ?, ?, ?)",
                       (row["id"], tenant, user, title, row["created_at"]))
        return row

    def list_conversations(self, tenant: str, user: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("""SELECT id, title, created_at FROM conversations
                 WHERE tenant_id=? AND user_id=? ORDER BY created_at DESC LIMIT 100""",
                              (tenant, user)).fetchall()
            return [dict(row) for row in rows]

    def owns_conversation(self, tenant: str, user: str, convo: str) -> bool:
        with self.connect() as db:
            return db.execute("""SELECT 1 FROM conversations
                 WHERE id=? AND tenant_id=? AND user_id=?""",
                              (convo, tenant, user)).fetchone() is not None

    def list_messages(self, convo: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("""SELECT id, role, content, created_at, sources
                FROM messages WHERE conversation_id=? ORDER BY created_at, rowid""",
                (convo,)).fetchall()
            return [{**dict(row), "sources": json.loads(row["sources"])} for row in rows]

    def add_message(self, convo: str, role: str, content: str,
                    sources: list[dict] | None = None) -> dict:
        msg = {"id": str(uuid4()), "role": role, "content": content,
               "created_at": utcnow(), "sources": sources or []}
        with self.connect() as db:
            db.execute("INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
                       (msg["id"], convo, role, content, msg["created_at"],
                        json.dumps(msg["sources"])))
        return msg
