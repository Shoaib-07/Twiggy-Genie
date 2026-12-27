from mcp.server.transport_security import TransportSecuritySettings
from contextlib import asynccontextmanager
from mcp_server.server import mcp
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.auth import router as auth_router
from app.restaurants import router as restaurant_router
from app.menus import router as menu_router
from app.carts import router as cart_router
from app.orders import router as order_router
from app.chat import router as chat_router

from mcp_server.server import mcp


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering backend with MCP",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://twiggy-genie-seven-lime.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Twiggy Genie API",
    }


app.include_router(auth_router)
app.include_router(restaurant_router)
app.include_router(menu_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(chat_router)


app.mount(
    "/mcp",
    mcp.streamable_http_app(
        streamable_http_path="/",
        transport_security=TransportSecuritySettings(
            allowed_hosts=[
                "twiggy-genie-9afh.onrender.com",
                "twiggy-genie-9afh.onrender.com:*",
            ],
            allowed_origins=[
                "https://twiggy-genie-seven-lime.vercel.app"
            ],
        ),
    ),
)
