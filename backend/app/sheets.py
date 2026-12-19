"""Reads the Trips and Expenses worksheets from Google Sheets (read-only)."""
import json
import gspread
from google.oauth2.service_account import Credentials
from .config import settings

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
TRIP_COLS = ["Trip_ID", "Trip_Name", "Destination", "Start_Date", "End_Date",
             "Total_Travellers", "Total_Budget", "Status"]
EXP_COLS = ["Expense_ID", "Date", "Trip_ID", "Category", "Description", "Amount", "Payment_Mode"]
MAX_ROW = 500  # data rows 5..500, header is row 4


def _client():
    if not settings.spreadsheet_id:
        raise RuntimeError("SPREADSHEET_ID is not set in .env")
    if settings.credentials_json:
        credentials_info = json.loads(settings.credentials_json)
        creds = Credentials.from_service_account_info(credentials_info, scopes=SCOPES)
    else:
        creds = Credentials.from_service_account_file(settings.credentials_file, scopes=SCOPES)
    return gspread.authorize(creds)


def read_sheet(sheet_name: str, columns: list[str]) -> list[dict]:
    ws = _client().open_by_key(settings.spreadsheet_id).worksheet(sheet_name)
    last_col = chr(64 + len(columns))
    rows = ws.get(f"A4:{last_col}{MAX_ROW}", value_render_option="UNFORMATTED_VALUE")
    if not rows:
        return []
    header = [str(h).strip() for h in (rows[0] + [""] * len(columns))[:len(columns)]]
    if header != columns:
        raise ValueError(f"'{sheet_name}' headers changed. Expected {columns}, found {header}")
    records = []
    for r in rows[1:]:
        padded = (list(r) + [""] * len(columns))[:len(columns)]
        if any(str(c).strip() for c in padded):
            records.append(dict(zip(columns, padded)))
    return records
