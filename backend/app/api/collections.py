"""Authenticated user-supplied data; never fetch Lazada or accept its cookies."""

import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.schemas.collection import CollectionResponse, CollectionStatusResponse
from app.services.collection.collection_service import process_collection, product_identity
from app.services.collection.file_parser import (
    CollectionValidationError,
    MAX_BYTES,
    MAX_ROWS,
    parse_file,
)
from database.models import User


router = APIRouter(prefix="/collections", tags=["Collections"], dependencies=[Depends(get_current_user)])


@router.get("/status", response_model=CollectionStatusResponse)
def collection_status():
    return {"status": "ready", "max_bytes": MAX_BYTES, "max_rows": MAX_ROWS}


async def read_body(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_BYTES:
            raise HTTPException(413, "Tối đa 5 MiB mỗi lần gửi; hãy chia dữ liệu thành nhiều file.")
    return bytes(body)


@router.post("/reviews", response_model=CollectionResponse, response_model_exclude_unset=True)
async def submit_reviews(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    raw = await read_body(request)
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise HTTPException(422, "Cần JSON object có product_url và mảng reviews.")
    return await run_in_threadpool(
        process_collection, db, owner_id=user.id, product_url=data.get("product_url"),
        product_name=data.get("product_name"), rows=data.get("reviews"), source="api",
    )


@router.post("/import", response_model=CollectionResponse, response_model_exclude_unset=True)
async def import_reviews(
    request: Request,
    format: str,
    product_name: str = "",
    product_url: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    raw = await read_body(request)
    rows, metadata = await run_in_threadpool(parse_file, raw, format.lower())
    product_id = product_identity(product_url)[0] if product_url else None
    if product_id is not None and metadata.get("product_url") and product_identity(metadata["product_url"])[0] != product_id:
        raise CollectionValidationError("product_url trong file không khớp URL đã nhập.")
    if product_id is not None and metadata.get("product_id") is not None and str(metadata["product_id"]) != product_id:
        raise CollectionValidationError("product_id trong file không khớp URL đã nhập.")
    return await run_in_threadpool(
        process_collection, db, owner_id=user.id, product_url=product_url,
        product_name=product_name if not product_url else product_name or metadata.get("product_name"),
        rows=rows, source=f"{format.lower()}_import",
    )
