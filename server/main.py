"""
Lapa Capital MCP Backend
Remote MCP server exposing Wave, Google Sheets, and Google Drive tools
to Claude.ai via the MCP HTTP+SSE transport.
"""
import sys
import os

# Allow imports from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server import Server
from mcp.server.sse import SseServerTransport
from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.responses import JSONResponse
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
import uvicorn

from server.config import settings
from tools.wave_tools import register_wave_tools
from tools.sheets_tools import register_sheets_tools
from tools.drive_tools import register_drive_tools


# ── Auth middleware ────────────────────────────────────────────────────────────

class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health",):
            return await call_next(request)
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or auth[7:] != settings.mcp_server_secret:
            return JSONResponse({"error": "Unauthorized"}, status_code=401)
        return await call_next(request)


# ── MCP Server setup ──────────────────────────────────────────────────────────

mcp_server = Server("lapa-capital-mcp")

if settings.wave_api_token:
    register_wave_tools(mcp_server)

if settings.google_service_account_json:
    if settings.sheets_cap_table_ids or settings.sheets_fee_tracking_id:
        register_sheets_tools(mcp_server)
    if settings.drive_entity_folder_ids or settings.drive_mgmt_folder_id:
        register_drive_tools(mcp_server)


# ── Starlette app ─────────────────────────────────────────────────────────────

sse = SseServerTransport("/messages/")


async def handle_sse(request: Request):
    async with sse.connect_sse(request.scope, request.receive, request._send) as streams:
        await mcp_server.run(
            streams[0], streams[1], mcp_server.create_initialization_options()
        )


async def health(request: Request):
    registered = []
    if settings.wave_api_token:
        registered.append("wave")
    if settings.google_service_account_json:
        if settings.sheets_cap_table_ids or settings.sheets_fee_tracking_id:
            registered.append("sheets")
        if settings.drive_entity_folder_ids or settings.drive_mgmt_folder_id:
            registered.append("drive")
    return JSONResponse({"status": "ok", "connectors": registered})


app = Starlette(
    routes=[
        Route("/health", health),
        Route("/sse", handle_sse),
        Mount("/messages/", app=sse.handle_post_message),
    ],
    middleware=[Middleware(BearerAuthMiddleware)],
)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=settings.port)
