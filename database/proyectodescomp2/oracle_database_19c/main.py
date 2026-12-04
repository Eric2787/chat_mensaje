from contextlib import asynccontextmanager
from fastapi import FastAPI
from application.use_cases import ApplyPendingMigrations, CheckDatabaseHealth, ListSchemaVersions
from config.settings import get_settings
from infrastructure.logging import configure_logging
from infrastructure.oracle import OracleHealthAdapter, OracleMigrationRepository, OraclePool
from presentation.api import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    pool = OraclePool(user=settings.oracle_user,
        password=settings.oracle_password.get_secret_value(), dsn=settings.oracle_dsn,
        minimum=settings.oracle_pool_min, maximum=settings.oracle_pool_max,
        increment=settings.oracle_pool_increment)
    repository = OracleMigrationRepository(pool)
    app.state.settings = settings
    app.state.health = CheckDatabaseHealth(OracleHealthAdapter(pool))
    app.state.list_versions = ListSchemaVersions(repository)
    app.state.apply_migrations = ApplyPendingMigrations(repository, settings.migrations_path)
    yield
    pool.close()

app = FastAPI(title="Oracle Database 19c Subsystem", version="1.0.0", lifespan=lifespan)
app.include_router(router)
