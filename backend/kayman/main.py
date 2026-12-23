from fastapi import FastAPI
from fastapi.middleware import Middleware
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from kayman.core.config import settings
from kayman.core.mcp.server import mount_mcp
from kayman.openapi import override_openapi
from kayman.routers import oauth_router, root_router, routers, tags
from kayman.util import (
    KustomJSONResponse,
    SPAStaticFiles,
    custom_generate_unique_id,
    lifespan,
    setup_exception_handlers,
    setup_logger,
)

setup_logger()

cors_middleware = Middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app = FastAPI(
    debug=settings.ENVIRONMENT == "local",
    title=settings.PROJECT_NAME,
    description="Kayman is the one-stop solution for personal finance",
    version="0.32.0",
    openapi_tags=tags,
    default_response_class=KustomJSONResponse,
    middleware=[cors_middleware],
    lifespan=lifespan,
    contact={"name": "Tomy Hsieh", "url": "https://github.com/tomy0000000"},
    license_info={
        "name": "MIT",
        "url": "https://github.com/tomy0000000/kayman/blob/main/LICENSE",
    },
    generate_unique_id_function=custom_generate_unique_id,
)
logger.info(f"Application created in {settings.ENVIRONMENT} environment")


# Add all routers under /api
for router in routers:
    app.include_router(router, prefix="/api")

# Add root-level routes before the static mount swallows them
app.include_router(root_router)
app.include_router(oauth_router)

# Override the OpenAPI generation to customize operationId
override_openapi(app)

# Serve the API as MCP tools, named after the customized operationIds
mcp = mount_mcp(app)

# Serve the built frontend at root
app.mount(
    "/", SPAStaticFiles(directory="static", html=True, check_dir=False), name="static"
)

# Log unhandled exceptions through loguru and return a clean 500
setup_exception_handlers(app)
