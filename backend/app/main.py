"""FastAPI application entry point"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.v1 import auth, orgs, knowledge, widgets, chat, analytics, public, crm, queue, feedback, flows, faq, whatsapp, push, agents, voice, websocket as ws_routes
from app.core.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="Chatbot Platform API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Routes
app.include_router(auth.router, prefix="/api/v1")
app.include_router(orgs.router, prefix="/api/v1")
app.include_router(knowledge.router, prefix="/api/v1")
app.include_router(widgets.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(public.router, prefix="/api/v1")
app.include_router(crm.router, prefix="/api/v1")
app.include_router(queue.router, prefix="/api/v1")
app.include_router(feedback.router, prefix="/api/v1")
app.include_router(flows.router, prefix="/api/v1")
app.include_router(faq.router, prefix="/api/v1")
app.include_router(whatsapp.router, prefix="/api/v1")
app.include_router(push.router, prefix="/api/v1")
app.include_router(agents.router, prefix="/api/v1")
app.include_router(voice.router, prefix="/api/v1")


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


# Widget embed script (served as static JS)
# WebSocket endpoint for real-time agent chat
@app.websocket("/ws/{conversation_id}/{user_type}")
async def ws_endpoint(websocket, conversation_id: str, user_type: str):
    await ws_routes.websocket_handler(websocket, conversation_id, user_type)


import os
widget_static = os.path.join(os.path.dirname(os.path.dirname(__file__)), "..", "frontend", "widget")
if os.path.exists(widget_static):
    app.mount("/widget", StaticFiles(directory=widget_static), name="widget")
