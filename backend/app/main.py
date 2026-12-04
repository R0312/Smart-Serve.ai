from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes.ai import router as ai_router
from app.api.routes.auth import router as auth_router
from app.api.routes.billing import router as billing_router
from app.api.routes.health import router as health_router
from app.api.routes.inventory import router as inventory_router
from app.api.routes.kds import router as kds_router
from app.api.routes.menu import router as menu_router
from app.api.routes.orders import router as orders_router
from app.api.routes.restaurant import router as restaurant_router
from app.api.routes.staff import router as staff_router
from app.api.routes.tables import router as tables_router
from app.core.config import settings
from app.core.exceptions import global_exception_handler
from app.core.logging import setup_logging
from app.database.session import engine


setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Agentic Restaurant POS Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(Exception, global_exception_handler)

# Register API routers
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(restaurant_router)
app.include_router(staff_router)
app.include_router(menu_router)
app.include_router(inventory_router)
app.include_router(tables_router)
app.include_router(orders_router)
app.include_router(kds_router)
app.include_router(billing_router)
app.include_router(ai_router)

# Serve zero-build POS frontend SPA at /pos
for _frontend_dir in (
    Path(__file__).resolve().parents[2] / "frontend",
    Path("/app/frontend"),
    Path("/frontend"),
):
    if _frontend_dir.is_dir():
        app.mount(
            "/pos",
            StaticFiles(directory=str(_frontend_dir), html=True),
            name="frontend",
        )
        break


@app.get("/")
async def root():
    return {
        "message": "Welcome to SmartServe AI",
        "version": settings.APP_VERSION,
        "status": "running",
        "ui_url": "/pos/",
    }
