from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db, async_session_maker
from app.graphql.schema import get_graphql_router
from app.middleware.correlation import CorrelationIdMiddleware
from app.seed import seed_database
from app.logger import get_logger
from app.metrics import metrics_endpoint
from app.config import get_settings

logger = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("service_starting", message="Starting GraphQL Login Service")
    
    from app.models.mfa import MFAEnrollmentSession
    await init_db()
    logger.info("database_initialized", message="Database initialized successfully")
    
    async with async_session_maker() as db:
        from sqlalchemy import select
        from app.models.user import User
        result = await db.execute(select(User).limit(1))
        if not result.scalar_one_or_none():
            await seed_database(db)
        else:
            logger.info("database_seeded", message="Database already contains seed data")
    
    yield
    
    logger.info("service_stopping", message="Shutting down GraphQL Login Service")


app = FastAPI(
    title="GraphQL Context-Aware Login Service",
    description="",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(CorrelationIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(get_graphql_router(), prefix="/graphql")


@app.get("/")
async def root():
    return {
        "service": "GraphQL Context-Aware Login Service",
        "version": "1.0.0",
        "graphql_endpoint": "/graphql",
        "documentation": "/docs",
        "metrics": "/metrics" if settings.ENABLE_METRICS else None,
    }


@app.get("/health")
async def health_check():
    logger.debug("health_check", message="Health check requested")
    return {"status": "healthy"}


@app.get("/metrics")
async def get_metrics():
    if not settings.ENABLE_METRICS:
        return {"error": "Metrics disabled"}
    return metrics_endpoint()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
