"""FastAPI app assembly (docs/architecture-plan.md, Task 1/9-15)."""

from __future__ import annotations

from fastapi import FastAPI

from src.database import Base, engine
from src.errors import register_exception_handlers
from src.routers.urls import api_router, redirect_router

# No Alembic in this assignment's scope (CON-01/CON-03): tables are created
# directly from the ORM metadata on import.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="URL Shortener Service")

register_exception_handlers(app)
app.include_router(api_router)
app.include_router(redirect_router)
