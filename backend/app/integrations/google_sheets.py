import io
from typing import Any, Dict, List, Optional, Tuple
import httpx
import openpyxl
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.core.config import get_settings
from app.core.logging import logger

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

SHEET_TABS = [
    "Menu",
    "Orders",
    "Order_Items",
    "Customers",
    "Delivery_Areas",
    "Sync_Failures",
]


class GoogleSheetsClient:
    """
    Google Sheets v4 client supporting:
    1. Service Account JSON (full read/write)
    2. OAuth 2.0 Installed App token.json (full read/write)
    3. Public XLSX export fallback (read-only when write credentials are not yet authorized)
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    def _get_api_service(self) -> Tuple[Optional[Any], str]:
        # 1. Try Service Account if configured
        sa_path_str = self.settings.GOOGLE_SERVICE_ACCOUNT_FILE
        if sa_path_str:
            sa_path = self.settings.resolve_path(sa_path_str)
            if sa_path.exists():
                creds = service_account.Credentials.from_service_account_file(
                    str(sa_path), scopes=SCOPES
                )
                service = build("sheets", "v4", credentials=creds, cache_discovery=False)
                return service, "service_account"

        # 2. Try OAuth token.json
        token_path = self.settings.resolve_path(self.settings.GOOGLE_TOKEN_FILE)
        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                token_path.write_text(creds.to_json(), encoding="utf-8")
            if creds and creds.valid:
                service = build("sheets", "v4", credentials=creds, cache_discovery=False)
                return service, "oauth2"

        return None, "public_readonly"

    def can_write(self) -> bool:
        service, mode = self._get_api_service()
        return service is not None and mode in {"service_account", "oauth2"}

    def get_auth_mode(self) -> str:
        _, mode = self._get_api_service()
        return mode

    def read_all_sheets(self) -> Dict[str, Dict[str, Any]]:
        """
        Returns {sheet_name: {"headers": [...], "rows": [dict, ...]}}.
        Uses Google Sheets API v4 if authenticated, otherwise falls back to XLSX export.
        """
        service, mode = self._get_api_service()
        sheet_id = self.settings.GOOGLE_SHEET_ID
        if service is not None:
            meta = (
                service.spreadsheets()
                .get(spreadsheetId=sheet_id, fields="sheets.properties.title")
                .execute()
            )
            titles = [s["properties"]["title"] for s in meta.get("sheets", [])]
            result: Dict[str, Dict[str, Any]] = {}
            for title in titles:
                resp = (
                    service.spreadsheets()
                    .values()
                    .get(spreadsheetId=sheet_id, range=f"'{title}'!A1:ZZ")
                    .execute()
                )
                values = resp.get("values", [])
                result[title] = self._rows_to_dicts(values)
            return result

        # Fallback: public XLSX export (read-only)
        xlsx_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"
        with httpx.Client(follow_redirects=True, timeout=25.0) as client:
            resp = client.get(xlsx_url)
            resp.raise_for_status()
        wb = openpyxl.load_workbook(io.BytesIO(resp.content), data_only=True)
        result = {}
        for title in wb.sheetnames:
            ws = wb[title]
            values = []
            for row in ws.iter_rows(values_only=True):
                row_list = ["" if v is None else str(v) for v in row]
                # Trim trailing empty cells
                while row_list and row_list[-1] == "":
                    row_list.pop()
                if any(cell != "" for cell in row_list):
                    values.append(row_list)
            result[title] = self._rows_to_dicts(values)
        return result

    @staticmethod
    def _rows_to_dicts(values: List[List[Any]]) -> Dict[str, Any]:
        if not values:
            return {"headers": [], "rows": []}
        raw_headers = [str(h).strip() for h in values[0]]
        headers = [h for h in raw_headers if h]
        rows: List[Dict[str, Any]] = []
        for idx, raw_row in enumerate(values[1:], start=2):
            row_dict: Dict[str, Any] = {"_sheet_row": idx}
            has_data = False
            for col_idx, header in enumerate(headers):
                val = raw_row[col_idx] if col_idx < len(raw_row) else ""
                if val != "" and val is not None:
                    has_data = True
                row_dict[header] = "" if val is None else str(val)
            if has_data:
                rows.append(row_dict)
        return {"headers": headers, "rows": rows}

    def upsert_row_by_key(
        self,
        sheet_name: str,
        key_column: str,
        key_value: str,
        row_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Update existing row matching key_column == key_value, or append a new row."""
        service, mode = self._get_api_service()
        if service is None:
            raise PermissionError(
                "Google Sheets write requires OAuth token.json or a Service Account JSON. "
                "Current mode is read-only."
            )
        sheet_id = self.settings.GOOGLE_SHEET_ID
        resp = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=sheet_id, range=f"'{sheet_name}'!A1:ZZ")
            .execute()
        )
        values = resp.get("values", [])
        if not values:
            raise ValueError(f"Sheet '{sheet_name}' has no header row")

        headers = [str(h).strip() for h in values[0]]
        if key_column not in headers:
            raise ValueError(f"Key column '{key_column}' not found in '{sheet_name}'")

        key_idx = headers.index(key_column)
        target_row_num: Optional[int] = None
        existing_row: List[Any] = []
        for r_idx, row in enumerate(values[1:], start=2):
            cell_val = str(row[key_idx]).strip() if key_idx < len(row) else ""
            if cell_val == str(key_value).strip():
                target_row_num = r_idx
                existing_row = list(row)
                break

        # Build aligned row preserving existing columns not in row_data
        aligned: List[Any] = []
        for c_idx, h in enumerate(headers):
            if h in row_data:
                val = row_data[h]
                if isinstance(val, bool):
                    val = "1" if val else "0"
                aligned.append("" if val is None else str(val))
            elif c_idx < len(existing_row):
                aligned.append(existing_row[c_idx])
            else:
                aligned.append("")

        if target_row_num is not None:
            service.spreadsheets().values().update(
                spreadsheetId=sheet_id,
                range=f"'{sheet_name}'!A{target_row_num}",
                valueInputOption="USER_ENTERED",
                body={"values": [aligned]},
            ).execute()
            return {"action": "updated", "row": target_row_num, "mode": mode}

        service.spreadsheets().values().append(
            spreadsheetId=sheet_id,
            range=f"'{sheet_name}'!A1",
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": [aligned]},
        ).execute()
        return {"action": "appended", "mode": mode}

    def add_column_header(self, sheet_name: str, column_name: str) -> Dict[str, Any]:
        service, mode = self._get_api_service()
        if service is None:
            raise PermissionError(
                "Adding a column to Google Sheets requires OAuth token.json or Service Account credentials."
            )
        sheet_id = self.settings.GOOGLE_SHEET_ID
        resp = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=sheet_id, range=f"'{sheet_name}'!1:1")
            .execute()
        )
        row1 = resp.get("values", [[]])[0]
        headers = [str(h).strip() for h in row1 if str(h).strip()]
        if column_name in headers:
            return {"action": "exists", "column": column_name}
        col_index = len(headers)  # 0-based
        col_letter = self._col_index_to_letter(col_index)
        service.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range=f"'{sheet_name}'!{col_letter}1",
            valueInputOption="USER_ENTERED",
            body={"values": [[column_name]]},
        ).execute()
        return {"action": "added", "column": column_name, "cell": f"{col_letter}1"}

    @staticmethod
    def _col_index_to_letter(idx: int) -> str:
        result = ""
        n = idx + 1
        while n > 0:
            n, rem = divmod(n - 1, 26)
            result = chr(65 + rem) + result
        return result
