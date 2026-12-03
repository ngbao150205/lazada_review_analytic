from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database.init_db import init_db

from app.api.errors import register_error_handlers
from app.api.router import router as api_router
from app.security.auth import allowed_origins


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create missing tables before accepting requests; preserve existing data.
    init_db()
    yield


app = FastAPI(
    title="Product Review Analysis API",
    description="Hybrid URL / Extension / File Collection + Sentiment Analysis System",
    version="1.0.0",
    lifespan=lifespan,
)
register_error_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(allowed_origins()),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def private_response_headers(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/auth/", "/products", "/collections", "/reviews", "/label-reports", "/admin/")):
        response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(api_router)


@app.get("/")
def home():
    return {"service": "Backend API", "status": "running"}
