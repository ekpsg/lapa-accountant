"""MCP tool definitions for Wave Accounting."""
from mcp.server import Server
from mcp.types import Tool, TextContent
from server.connectors.wave import WaveClient
from server.config import settings
import json


def register_wave_tools(server: Server) -> None:
    client = WaveClient(settings.wave_api_token)
    business_ids = settings.wave_business_id_list()

    def _resolve_business(business_name_or_id: str) -> str:
        """Accept a Wave business ID directly or match by position label."""
        if business_name_or_id in business_ids:
            return business_name_or_id
        # try numeric index
        try:
            idx = int(business_name_or_id)
            return business_ids[idx]
        except (ValueError, IndexError):
            pass
        return business_name_or_id  # pass through — Wave will reject if invalid

    @server.call_tool()
    async def wave_list_businesses(arguments: dict) -> list[TextContent]:
        businesses = await client.list_businesses()
        return [TextContent(type="text", text=json.dumps(businesses, indent=2))]

    @server.call_tool()
    async def wave_list_transactions(arguments: dict) -> list[TextContent]:
        """List transactions for a business with optional date range."""
        biz = _resolve_business(arguments["business_id"])
        result = await client.list_transactions(
            biz,
            start_date=arguments.get("start_date"),
            end_date=arguments.get("end_date"),
            page=arguments.get("page", 1),
            page_size=arguments.get("page_size", 100),
        )
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    @server.call_tool()
    async def wave_create_transaction(arguments: dict) -> list[TextContent]:
        biz = _resolve_business(arguments["business_id"])
        tx = await client.create_transaction(
            biz,
            date=arguments["date"],
            description=arguments["description"],
            line_items=arguments["line_items"],
        )
        return [TextContent(type="text", text=json.dumps(tx, indent=2))]

    @server.call_tool()
    async def wave_list_accounts(arguments: dict) -> list[TextContent]:
        biz = _resolve_business(arguments["business_id"])
        accounts = await client.list_accounts(biz)
        return [TextContent(type="text", text=json.dumps(accounts, indent=2))]

    @server.call_tool()
    async def wave_balance_sheet(arguments: dict) -> list[TextContent]:
        biz = _resolve_business(arguments["business_id"])
        report = await client.get_balance_sheet(biz, end_date=arguments["end_date"])
        return [TextContent(type="text", text=json.dumps(report, indent=2))]

    @server.call_tool()
    async def wave_profit_and_loss(arguments: dict) -> list[TextContent]:
        biz = _resolve_business(arguments["business_id"])
        report = await client.get_profit_and_loss(
            biz,
            start_date=arguments["start_date"],
            end_date=arguments["end_date"],
        )
        return [TextContent(type="text", text=json.dumps(report, indent=2))]

    @server.call_tool()
    async def wave_list_ap_ar(arguments: dict) -> list[TextContent]:
        """List outstanding AR (invoices) and AP (bills) for a business."""
        biz = _resolve_business(arguments["business_id"])
        ar = await client.list_invoices(biz, status=arguments.get("ar_status", "UNPAID"))
        ap = await client.list_bills(biz, status=arguments.get("ap_status", "UNPAID"))
        result = {"accounts_receivable": ar, "accounts_payable": ap}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    @server.call_tool()
    async def wave_year_end_package(arguments: dict) -> list[TextContent]:
        """Generate a year-end summary package for a business (BS + P&L + AP/AR)."""
        biz = _resolve_business(arguments["business_id"])
        year = arguments["year"]
        start = f"{year}-01-01"
        end = f"{year}-12-31"
        bs = await client.get_balance_sheet(biz, end_date=end)
        pl = await client.get_profit_and_loss(biz, start_date=start, end_date=end)
        ar = await client.list_invoices(biz)
        ap = await client.list_bills(biz)
        package = {
            "business_id": biz,
            "year": year,
            "balance_sheet": bs,
            "profit_and_loss": pl,
            "outstanding_ar": ar,
            "outstanding_ap": ap,
        }
        return [TextContent(type="text", text=json.dumps(package, indent=2))]

    # Register tool schemas
    server.list_tools_handler = _make_list_tools_handler(server)


def _make_list_tools_handler(server: Server):
    existing = getattr(server, "_list_tools_handler", None)

    async def handler():
        base = await existing() if existing else []
        return base + [
            Tool(
                name="wave_list_businesses",
                description="List all Wave businesses (SPVs + management entity) linked to this account.",
                inputSchema={"type": "object", "properties": {}, "required": []},
            ),
            Tool(
                name="wave_list_transactions",
                description="List transactions for a Wave business. Supports date filtering and pagination.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string", "description": "Wave business ID"},
                        "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                        "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                        "page": {"type": "integer", "default": 1},
                        "page_size": {"type": "integer", "default": 100},
                    },
                    "required": ["business_id"],
                },
            ),
            Tool(
                name="wave_create_transaction",
                description="Create a journal transaction in Wave.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "date": {"type": "string", "description": "YYYY-MM-DD"},
                        "description": {"type": "string"},
                        "line_items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "account_id": {"type": "string"},
                                    "amount": {"type": "number"},
                                    "direction": {"type": "string", "enum": ["DEBIT", "CREDIT"]},
                                },
                                "required": ["account_id", "amount", "direction"],
                            },
                        },
                    },
                    "required": ["business_id", "date", "description", "line_items"],
                },
            ),
            Tool(
                name="wave_list_accounts",
                description="List the chart of accounts for a Wave business.",
                inputSchema={
                    "type": "object",
                    "properties": {"business_id": {"type": "string"}},
                    "required": ["business_id"],
                },
            ),
            Tool(
                name="wave_balance_sheet",
                description="Get the balance sheet report for a Wave business at a given date.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                    },
                    "required": ["business_id", "end_date"],
                },
            ),
            Tool(
                name="wave_profit_and_loss",
                description="Get the P&L report for a Wave business for a date range.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                        "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                    },
                    "required": ["business_id", "start_date", "end_date"],
                },
            ),
            Tool(
                name="wave_list_ap_ar",
                description="List outstanding accounts payable and receivable for a business.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "ar_status": {
                            "type": "string",
                            "enum": ["UNPAID", "PAID", "OVERDUE", "ALL"],
                            "default": "UNPAID",
                        },
                        "ap_status": {
                            "type": "string",
                            "enum": ["UNPAID", "PAID", "OVERDUE", "ALL"],
                            "default": "UNPAID",
                        },
                    },
                    "required": ["business_id"],
                },
            ),
            Tool(
                name="wave_year_end_package",
                description="Generate a complete year-end accounting package (BS, P&L, open AP/AR) for one business.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "business_id": {"type": "string"},
                        "year": {"type": "integer", "description": "e.g. 2024"},
                    },
                    "required": ["business_id", "year"],
                },
            ),
        ]

    return handler
