"""FastAPI application: routes, CORS (outermost) and origin-secret middleware."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastmcp.utilities.lifespan import combine_lifespans

from app.api import router
from app.db import init_db
from app.mcp_server import mcp
from app.security import OriginSecretMiddleware


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create tables on startup."""
    init_db()
    yield


mcp_app = mcp.http_app(path="/", stateless_http=True)
app = FastAPI(title="Loan & Savings Simulator", lifespan=combine_lifespans(lifespan, mcp_app.lifespan))
app.include_router(router)
app.mount("/mcp", mcp_app)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check, no auth."""
    return {"status": "ok"}


# Added last = outermost, so CORS answers preflight before the secret check.
app.add_middleware(OriginSecretMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.environ.get("CORS_ORIGIN", "*").split(",")],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
