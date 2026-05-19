"""MCP tool definitions for Google Drive — legal docs, K-1s, accounting files."""
from mcp.server import Server
from mcp.types import Tool, TextContent
from server.connectors.drive import DriveClient
from server.config import settings
import json
import base64


def register_drive_tools(server: Server) -> None:
    client = DriveClient(settings.google_service_account_info())
    entity_folders = settings.drive_entity_folder_id_list()
    mgmt_folder = settings.drive_mgmt_folder_id

    def _resolve_folder(arguments: dict) -> str | None:
        if "folder_id" in arguments:
            return arguments["folder_id"]
        if "spv_index" in arguments:
            return entity_folders[arguments["spv_index"]]
        if arguments.get("entity") == "management":
            return mgmt_folder
        return None

    @server.call_tool()
    async def drive_list_folder(arguments: dict) -> list[TextContent]:
        """List files in a Drive folder (by SPV index, 'management', or explicit folder ID)."""
        folder_id = _resolve_folder(arguments)
        if not folder_id:
            return [TextContent(type="text", text="Error: provide folder_id, spv_index, or entity='management'")]
        files = client.list_folder(folder_id, recursive=arguments.get("recursive", False))
        simplified = [
            {"id": f["id"], "name": f["name"], "mimeType": f["mimeType"], "modifiedTime": f.get("modifiedTime")}
            for f in files
        ]
        return [TextContent(type="text", text=json.dumps(simplified, indent=2))]

    @server.call_tool()
    async def drive_search(arguments: dict) -> list[TextContent]:
        """Full-text search in Drive, optionally scoped to an entity folder."""
        folder_id = _resolve_folder(arguments)
        results = client.search(arguments["query"], parent_folder_id=folder_id)
        simplified = [
            {"id": f["id"], "name": f["name"], "mimeType": f["mimeType"], "webViewLink": f.get("webViewLink")}
            for f in results
        ]
        return [TextContent(type="text", text=json.dumps(simplified, indent=2))]

    @server.call_tool()
    async def drive_read_text_file(arguments: dict) -> list[TextContent]:
        """Read a plain-text or Google Doc as text (for legal docs, memos, etc.)."""
        meta = client.get_file_metadata(arguments["file_id"])
        text = client.read_text_file(arguments["file_id"], meta["mimeType"])
        return [TextContent(type="text", text=text)]

    @server.call_tool()
    async def drive_get_file_metadata(arguments: dict) -> list[TextContent]:
        """Get metadata for a Drive file (name, type, last modified, link)."""
        meta = client.get_file_metadata(arguments["file_id"])
        return [TextContent(type="text", text=json.dumps(meta, indent=2))]

    @server.call_tool()
    async def drive_download_file_base64(arguments: dict) -> list[TextContent]:
        """Download a binary file (PDF, Excel, etc.) as base64 for inspection."""
        meta = client.get_file_metadata(arguments["file_id"])
        raw = client.download_file(arguments["file_id"], meta["mimeType"])
        encoded = base64.b64encode(raw).decode("ascii")
        return [
            TextContent(
                type="text",
                text=json.dumps(
                    {"file_id": arguments["file_id"], "name": meta["name"], "base64": encoded},
                    indent=2,
                ),
            )
        ]

    server.list_tools_handler = _make_list_tools_handler(server)


def _make_list_tools_handler(server: Server):
    existing = getattr(server, "_list_tools_handler", None)

    async def handler():
        base = await existing() if existing else []
        return base + [
            Tool(
                name="drive_list_folder",
                description=(
                    "List files in a Google Drive folder. "
                    "Use spv_index (0–7) for an SPV folder, entity='management' for the management entity folder, "
                    "or provide a folder_id directly. Set recursive=true to include subfolders."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "spv_index": {"type": "integer"},
                        "entity": {"type": "string", "enum": ["management"]},
                        "folder_id": {"type": "string"},
                        "recursive": {"type": "boolean", "default": False},
                    },
                },
            ),
            Tool(
                name="drive_search",
                description=(
                    "Full-text search across Google Drive files. "
                    "Optionally scope to an SPV or management folder."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search terms"},
                        "spv_index": {"type": "integer"},
                        "entity": {"type": "string", "enum": ["management"]},
                        "folder_id": {"type": "string"},
                    },
                    "required": ["query"],
                },
            ),
            Tool(
                name="drive_read_text_file",
                description="Read the text content of a Google Doc or plain-text file in Drive.",
                inputSchema={
                    "type": "object",
                    "properties": {"file_id": {"type": "string"}},
                    "required": ["file_id"],
                },
            ),
            Tool(
                name="drive_get_file_metadata",
                description="Get metadata for a Drive file: name, MIME type, last modified, view link.",
                inputSchema={
                    "type": "object",
                    "properties": {"file_id": {"type": "string"}},
                    "required": ["file_id"],
                },
            ),
            Tool(
                name="drive_download_file_base64",
                description=(
                    "Download a Drive file (PDF, Excel, etc.) as base64-encoded bytes. "
                    "Use for binary files that cannot be read as text."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {"file_id": {"type": "string"}},
                    "required": ["file_id"],
                },
            ),
        ]

    return handler
