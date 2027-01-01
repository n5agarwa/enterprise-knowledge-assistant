"""FastAPI application factory for a source-grounded knowledge assistant."""
from collections.abc import Iterator
from io import BytesIO
import json
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from pypdf import PdfReader

from .db import Database
from .llm import OfflineDemoResponder, OpenAIEmbedder, OpenAIResponder
from .retrieval import Retriever, chunks_from_text
from .security import Principal, principal_dependency
from .settings import Settings, load_settings

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).parent / "static"


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=100)


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


def extract_text(filename: str, blob: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".md"):
        try:
            return blob.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise HTTPException(422, "Text files must be UTF-8") from error
    if ext == ".pdf":
        try:
            reader = PdfReader(BytesIO(blob))
            if len(reader.pages) > 50:
                raise HTTPException(413, "PDF must contain no more than 50 pages")
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(422, "Could not read PDF text") from error
    raise HTTPException(415, "Supported formats: .txt, .md, .pdf")


def sse(event: str, obj: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(obj, ensure_ascii=False)}\n\n"


def create_app(settings: Settings | None = None, *, responder=None, embedder=None) -> FastAPI:
    settings = settings or load_settings()
    db = Database(settings.db_path)
    if settings.openai_api_key and embedder is None:
        embedder = OpenAIEmbedder(settings.openai_api_key, settings.embedding_model)
    if responder is None:
        responder = (OpenAIResponder(settings.openai_api_key, settings.openai_model)
                     if settings.openai_api_key else
                     OfflineDemoResponder() if settings.demo_mode else None)
    retrieval = Retriever(db, embedder)
    auth = principal_dependency(settings)
    app = FastAPI(title="Enterprise Knowledge Assistant", version="0.1.0",
                  description="Tenant-scoped document Q&A with sourced conversational responses")
    app.state.db = db
    app.state.retrieval = retrieval

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/config")
    def config():
        return {"demo_mode": settings.demo_mode, "llm_configured": bool(settings.openai_api_key),
                "model": settings.openai_model if settings.openai_api_key else "offline-demo"}

    @app.get("/api/me")
    def whoami(principal: Principal = Depends(auth)):
        return {"tenant_id": principal.tenant_id, "user_id": principal.user_id}

    @app.post("/api/documents", status_code=201)
    async def upload_document(file: UploadFile = File(...), principal: Principal = Depends(auth)):
        safe_name = Path(file.filename or "").name
        if not safe_name or Path(safe_name).suffix.lower() not in (".txt", ".md", ".pdf"):
            raise HTTPException(415, "Supported formats: .txt, .md, .pdf")
        raw = await file.read(settings.max_upload_bytes + 1)
        if len(raw) > settings.max_upload_bytes:
            raise HTTPException(413, "File too large (limit 2 MiB)")
        content = extract_text(safe_name, raw)
        if len(content) > settings.max_document_chars:
            raise HTTPException(413, "Extracted document exceeds character limit")
        passages = chunks_from_text(content)
        if not passages:
            raise HTTPException(422, "No extractable text found")
        try:
            vectors = embedder.embed_documents(passages) if embedder else None
        except Exception as error:
            logger.exception("Embedding request failed")
            raise HTTPException(502, "Embedding provider unavailable") from error
        return db.add_document(principal.tenant_id, safe_name, passages, vectors)

    @app.get("/api/documents")
    def list_documents(principal: Principal = Depends(auth)):
        return db.list_documents(principal.tenant_id)

    @app.delete("/api/documents/{document_id}", status_code=204)
    def remove_document(document_id: str, principal: Principal = Depends(auth)):
        if not db.delete_document(principal.tenant_id, document_id):
            raise HTTPException(404, "Document not found")
        return None

    @app.post("/api/conversations", status_code=201)
    def new_conversation(request: ConversationCreate, principal: Principal = Depends(auth)):
        return db.create_conversation(principal.tenant_id, principal.user_id, request.title.strip())

    @app.get("/api/conversations")
    def list_conversations(principal: Principal = Depends(auth)):
        return db.list_conversations(principal.tenant_id, principal.user_id)

    def check_conversation(conversation_id: str, principal: Principal):
        if not db.owns_conversation(principal.tenant_id, principal.user_id, conversation_id):
            raise HTTPException(404, "Conversation not found")

    @app.get("/api/conversations/{conversation_id}/messages")
    def list_messages(conversation_id: str, principal: Principal = Depends(auth)):
        check_conversation(conversation_id, principal)
        return db.list_messages(conversation_id)

    def prepare_chat(conversation_id: str, content: str, principal: Principal):
        check_conversation(conversation_id, principal)
        if responder is None:
            raise HTTPException(503, "OPENAI_API_KEY required in non-demo mode")
        try:
            sources = retrieval.search(principal.tenant_id, content)
        except Exception as error:
            logger.exception("Retrieval failed")
            raise HTTPException(502, "Retrieval provider unavailable") from error
        # The message is persisted before generation to preserve the user's prompt if it fails.
        db.add_message(conversation_id, "user", content)
        recent = db.list_messages(conversation_id)[-settings.max_history_messages:]
        messages = [{"role": item["role"], "content": item["content"]} for item in recent]
        public_sources = [
            {"citation": i, "document_id": src["document_id"],
             "filename": src["filename"], "chunk_index": src["chunk_index"],
             "snippet": src["content"][:350], "score": src["score"]}
            for i, src in enumerate(sources, start=1)
        ]
        return sources, public_sources, messages

    @app.post("/api/conversations/{conversation_id}/messages")
    def send_message(conversation_id: str, request: ChatRequest,
                     principal: Principal = Depends(auth)):
        sources, public_sources, messages = prepare_chat(conversation_id, request.content, principal)
        try:
            reply = "".join(responder.stream(messages, sources)).strip()
        except Exception as error:
            logger.exception("Generation failed")
            raise HTTPException(502, "Model provider unavailable") from error
        if not reply:
            raise HTTPException(502, "Model returned no response")
        return db.add_message(conversation_id, "assistant", reply, public_sources)

    @app.post("/api/conversations/{conversation_id}/messages/stream")
    def stream_message(conversation_id: str, request: ChatRequest,
                       principal: Principal = Depends(auth)):
        sources, public_sources, messages = prepare_chat(conversation_id, request.content, principal)

        def events() -> Iterator[str]:
            yield sse("sources", {"sources": public_sources})
            output: list[str] = []
            try:
                for text in responder.stream(messages, sources):
                    if text:
                        output.append(text)
                        yield sse("delta", {"text": text})
                if not "".join(output).strip():
                    raise RuntimeError("Model returned no response")
                saved = db.add_message(conversation_id, "assistant", "".join(output),
                                       public_sources)
                yield sse("done", {"message_id": saved["id"]})
            except Exception:
                logger.exception("Streaming generation failed")
                yield sse("error", {"detail": "Model provider unavailable"})

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app
