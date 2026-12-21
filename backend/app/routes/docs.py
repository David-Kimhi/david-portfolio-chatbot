from fastapi import APIRouter, Depends, Request

from backend.app.core.security import require_jwt
from backend.app.schemas.docs import IngestItem, UpdateItem
from backend.app.services.documents import delete_document, ingest_documents, list_documents, update_document

router = APIRouter(tags=["docs"])


@router.post("/api/ingest")
async def ingest(items: list[IngestItem], request: Request, user=Depends(require_jwt)):
    return await ingest_documents(items, embed_model=request.app.state.embed)


@router.get("/api/docs")
async def list_docs(user=Depends(require_jwt)):
    return {"docs": await list_documents()}


@router.put("/api/docs/{doc_id}")
async def update_doc(doc_id: str, item: UpdateItem, request: Request, user=Depends(require_jwt)):
    return await update_document(doc_id, item, embed_model=request.app.state.embed)


@router.delete("/api/docs/{doc_id}")
async def delete_doc(doc_id: str, user=Depends(require_jwt)):
    return await delete_document(doc_id)
