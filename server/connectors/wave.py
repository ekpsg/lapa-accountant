"""Wave Accounting GraphQL connector."""
import httpx
from typing import Any

WAVE_API_URL = "https://gql.waveapps.com/graphql/public"


class WaveClient:
    def __init__(self, api_token: str):
        self._token = api_token
        self._headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        }

    async def query(self, gql: str, variables: dict | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"query": gql}
        if variables:
            payload["variables"] = variables
        async with httpx.AsyncClient() as client:
            resp = await client.post(WAVE_API_URL, json=payload, headers=self._headers, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        if "errors" in data:
            raise ValueError(f"Wave API errors: {data['errors']}")
        return data.get("data", {})

    # ── Businesses ────────────────────────────────────────────────────────────

    async def list_businesses(self) -> list[dict]:
        gql = """
        query {
          businesses(page: 1, pageSize: 20) {
            edges { node { id name isPersonal } }
          }
        }
        """
        data = await self.query(gql)
        return [e["node"] for e in data["businesses"]["edges"]]

    # ── Transactions ─────────────────────────────────────────────────────────

    async def list_transactions(
        self,
        business_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> dict:
        gql = """
        query($businessId: ID!, $page: Int!, $pageSize: Int!, $startDate: Date, $endDate: Date) {
          business(id: $businessId) {
            transactions(
              page: $page
              pageSize: $pageSize
              startDate: $startDate
              endDate: $endDate
            ) {
              pageInfo { currentPage totalPages totalCount }
              edges {
                node {
                  id
                  date
                  description
                  amount
                  direction
                  account { id name }
                  anchor { amount }
                }
              }
            }
          }
        }
        """
        vars: dict[str, Any] = {
            "businessId": business_id,
            "page": page,
            "pageSize": page_size,
        }
        if start_date:
            vars["startDate"] = start_date
        if end_date:
            vars["endDate"] = end_date
        data = await self.query(gql, vars)
        return data["business"]["transactions"]

    async def create_transaction(
        self,
        business_id: str,
        date: str,
        description: str,
        line_items: list[dict],
    ) -> dict:
        """Create a journal transaction. line_items: [{account_id, amount, direction}]"""
        gql = """
        mutation($input: CreateTransactionInput!) {
          transactionCreate(input: $input) {
            didSucceed
            inputErrors { code message path }
            transaction { id date description }
          }
        }
        """
        vars = {
            "input": {
                "businessId": business_id,
                "externalId": f"{business_id}-{date}",
                "date": date,
                "description": description,
                "lineItems": [
                    {
                        "accountId": li["account_id"],
                        "amount": str(li["amount"]),
                        "direction": li["direction"].upper(),
                    }
                    for li in line_items
                ],
            }
        }
        data = await self.query(gql, vars)
        result = data["transactionCreate"]
        if not result["didSucceed"]:
            raise ValueError(f"Transaction create failed: {result['inputErrors']}")
        return result["transaction"]

    # ── Accounts (chart of accounts) ─────────────────────────────────────────

    async def list_accounts(self, business_id: str) -> list[dict]:
        gql = """
        query($businessId: ID!) {
          business(id: $businessId) {
            accounts(page: 1, pageSize: 200) {
              edges { node { id name type { name } subtype { name } isArchived } }
            }
          }
        }
        """
        data = await self.query(gql, {"businessId": business_id})
        return [e["node"] for e in data["business"]["accounts"]["edges"]]

    # ── Reports ───────────────────────────────────────────────────────────────

    async def get_balance_sheet(
        self, business_id: str, end_date: str
    ) -> dict:
        gql = """
        query($businessId: ID!, $endDate: Date!) {
          business(id: $businessId) {
            reports {
              balanceSheet(endDate: $endDate) {
                assets     { name total }
                liabilities { name total }
                equity      { name total }
              }
            }
          }
        }
        """
        data = await self.query(gql, {"businessId": business_id, "endDate": end_date})
        return data["business"]["reports"]["balanceSheet"]

    async def get_profit_and_loss(
        self, business_id: str, start_date: str, end_date: str
    ) -> dict:
        gql = """
        query($businessId: ID!, $startDate: Date!, $endDate: Date!) {
          business(id: $businessId) {
            reports {
              profitAndLoss(startDate: $startDate, endDate: $endDate) {
                income   { name total }
                expenses { name total }
                netIncome
              }
            }
          }
        }
        """
        data = await self.query(
            gql,
            {"businessId": business_id, "startDate": start_date, "endDate": end_date},
        )
        return data["business"]["reports"]["profitAndLoss"]

    # ── Customers / Vendors (AP/AR) ───────────────────────────────────────────

    async def list_customers(self, business_id: str) -> list[dict]:
        gql = """
        query($businessId: ID!) {
          business(id: $businessId) {
            customers(page: 1, pageSize: 200) {
              edges { node { id name email } }
            }
          }
        }
        """
        data = await self.query(gql, {"businessId": business_id})
        return [e["node"] for e in data["business"]["customers"]["edges"]]

    async def list_vendors(self, business_id: str) -> list[dict]:
        gql = """
        query($businessId: ID!) {
          business(id: $businessId) {
            vendors(page: 1, pageSize: 200) {
              edges { node { id name email } }
            }
          }
        }
        """
        data = await self.query(gql, {"businessId": business_id})
        return [e["node"] for e in data["business"]["vendors"]["edges"]]

    async def list_invoices(
        self, business_id: str, status: str | None = None
    ) -> list[dict]:
        status_filter = f'status: {status.upper()}' if status else ""
        gql = f"""
        query($businessId: ID!) {{
          business(id: $businessId) {{
            invoices(page: 1, pageSize: 200 {status_filter}) {{
              edges {{
                node {{
                  id invoiceNumber status total amountDue
                  customer {{ name }}
                  invoiceDate dueDate
                }}
              }}
            }}
          }}
        }}
        """
        data = await self.query(gql, {"businessId": business_id})
        return [e["node"] for e in data["business"]["invoices"]["edges"]]

    async def list_bills(
        self, business_id: str, status: str | None = None
    ) -> list[dict]:
        status_filter = f'status: {status.upper()}' if status else ""
        gql = f"""
        query($businessId: ID!) {{
          business(id: $businessId) {{
            bills(page: 1, pageSize: 200 {status_filter}) {{
              edges {{
                node {{
                  id billNumber status total amountDue
                  vendor {{ name }}
                  billDate dueDate
                }}
              }}
            }}
          }}
        }}
        """
        data = await self.query(gql, {"businessId": business_id})
        return [e["node"] for e in data["business"]["bills"]["edges"]]
