"""Google Sheets connector using a service account."""
from google.oauth2.service_account import Credentials
import gspread


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]


class SheetsClient:
    def __init__(self, service_account_info: dict):
        creds = Credentials.from_service_account_info(service_account_info, scopes=SCOPES)
        self._gc = gspread.authorize(creds)

    def open_by_id(self, sheet_id: str) -> gspread.Spreadsheet:
        return self._gc.open_by_key(sheet_id)

    def read_sheet(self, sheet_id: str, worksheet: str | int = 0) -> list[list]:
        """Return all values from a worksheet (list of rows)."""
        wb = self.open_by_id(sheet_id)
        ws = wb.get_worksheet(worksheet) if isinstance(worksheet, int) else wb.worksheet(worksheet)
        return ws.get_all_values()

    def read_sheet_as_records(self, sheet_id: str, worksheet: str | int = 0) -> list[dict]:
        """Return rows as dicts keyed by header row."""
        wb = self.open_by_id(sheet_id)
        ws = wb.get_worksheet(worksheet) if isinstance(worksheet, int) else wb.worksheet(worksheet)
        return ws.get_all_records()

    def write_row(
        self, sheet_id: str, worksheet: str | int, row: int, values: list
    ) -> None:
        wb = self.open_by_id(sheet_id)
        ws = wb.get_worksheet(worksheet) if isinstance(worksheet, int) else wb.worksheet(worksheet)
        ws.update(f"A{row}", [values])

    def append_row(self, sheet_id: str, worksheet: str | int, values: list) -> None:
        wb = self.open_by_id(sheet_id)
        ws = wb.get_worksheet(worksheet) if isinstance(worksheet, int) else wb.worksheet(worksheet)
        ws.append_row(values)

    def update_cell(
        self, sheet_id: str, worksheet: str | int, row: int, col: int, value
    ) -> None:
        wb = self.open_by_id(sheet_id)
        ws = wb.get_worksheet(worksheet) if isinstance(worksheet, int) else wb.worksheet(worksheet)
        ws.update_cell(row, col, value)

    def list_worksheets(self, sheet_id: str) -> list[str]:
        wb = self.open_by_id(sheet_id)
        return [ws.title for ws in wb.worksheets()]
