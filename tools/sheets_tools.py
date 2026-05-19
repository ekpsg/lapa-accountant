"""MCP tool definitions for Google Sheets — cap table and fee tracking."""
from mcp.server import Server
from mcp.types import Tool, TextContent
from server.connectors.sheets import SheetsClient
from server.config import settings
import json


def register_sheets_tools(server: Server) -> None:
    client = SheetsClient(settings.google_service_account_info())
    cap_table_ids = settings.sheets_cap_table_id_list()
    fee_tracking_id = settings.sheets_fee_tracking_id

    @server.call_tool()
    async def sheets_read_cap_table(arguments: dict) -> list[TextContent]:
        """Read cap table for a specific SPV (by index 0–7 or sheet ID)."""
        sheet_id = arguments.get("sheet_id")
        if not sheet_id:
            idx = arguments.get("spv_index", 0)
            sheet_id = cap_table_ids[idx]
        worksheet = arguments.get("worksheet", 0)
        records = client.read_sheet_as_records(sheet_id, worksheet)
        return [TextContent(type="text", text=json.dumps(records, indent=2))]

    @server.call_tool()
    async def sheets_read_fee_tracking(arguments: dict) -> list[TextContent]:
        """Read the management fee and promote tracking sheet."""
        worksheet = arguments.get("worksheet", 0)
        records = client.read_sheet_as_records(fee_tracking_id, worksheet)
        return [TextContent(type="text", text=json.dumps(records, indent=2))]

    @server.call_tool()
    async def sheets_append_fee_entry(arguments: dict) -> list[TextContent]:
        """Append a row to the fee tracking sheet."""
        worksheet = arguments.get("worksheet", 0)
        client.append_row(fee_tracking_id, worksheet, arguments["values"])
        return [TextContent(type="text", text="Row appended successfully.")]

    @server.call_tool()
    async def sheets_read_range(arguments: dict) -> list[TextContent]:
        """Read raw values from any sheet by ID and worksheet name/index."""
        records = client.read_sheet(arguments["sheet_id"], arguments.get("worksheet", 0))
        return [TextContent(type="text", text=json.dumps(records, indent=2))]

    @server.call_tool()
    async def sheets_write_row(arguments: dict) -> list[TextContent]:
        """Overwrite a specific row (1-indexed) in a sheet."""
        client.write_row(
            arguments["sheet_id"],
            arguments.get("worksheet", 0),
            arguments["row"],
            arguments["values"],
        )
        return [TextContent(type="text", text=f"Row {arguments['row']} updated.")]

    @server.call_tool()
    async def sheets_list_worksheets(arguments: dict) -> list[TextContent]:
        """List worksheet tabs in a spreadsheet."""
        tabs = client.list_worksheets(arguments["sheet_id"])
        return [TextContent(type="text", text=json.dumps(tabs, indent=2))]

    server.list_tools_handler = _make_list_tools_handler(server)


def _make_list_tools_handler(server: Server):
    existing = getattr(server, "_list_tools_handler", None)

    async def handler():
        base = await existing() if existing else []
        return base + [
            Tool(
                name="sheets_read_cap_table",
                description="Read the cap table sheet for an SPV. Specify spv_index (0-7) or sheet_id directly.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "spv_index": {"type": "integer", "description": "0-based index of the SPV"},
                        "sheet_id": {"type": "string", "description": "Override with explicit Google Sheet ID"},
                        "worksheet": {"description": "Worksheet name or 0-based index", "default": 0},
                    },
                },
            ),
            Tool(
                name="sheets_read_fee_tracking",
                description="Read the management fee and promote tracking Google Sheet.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "worksheet": {"description": "Worksheet name or 0-based index", "default": 0},
                    },
                },
            ),
            Tool(
                name="sheets_append_fee_entry",
                description="Append a new row to the fee tracking sheet (e.g. a new fee charge or promote distribution).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "values": {
                            "type": "array",
                            "items": {},
                            "description": "Array of cell values for the new row",
                        },
                        "worksheet": {"description": "Worksheet name or 0-based index", "default": 0},
                    },
                    "required": ["values"],
                },
            ),
            Tool(
                name="sheets_read_range",
                description="Read all values from any Google Sheet by ID.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "sheet_id": {"type": "string"},
                        "worksheet": {"description": "Worksheet name or 0-based index", "default": 0},
                    },
                    "required": ["sheet_id"],
                },
            ),
            Tool(
                name="sheets_write_row",
                description="Overwrite a specific row in a Google Sheet.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "sheet_id": {"type": "string"},
                        "worksheet": {"description": "Worksheet name or 0-based index", "default": 0},
                        "row": {"type": "integer", "description": "1-indexed row number"},
                        "values": {"type": "array", "items": {}},
                    },
                    "required": ["sheet_id", "row", "values"],
                },
            ),
            Tool(
                name="sheets_list_worksheets",
                description="List all worksheet tab names in a Google Spreadsheet.",
                inputSchema={
                    "type": "object",
                    "properties": {"sheet_id": {"type": "string"}},
                    "required": ["sheet_id"],
                },
            ),
        ]

    return handler
