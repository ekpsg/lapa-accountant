"""Google Drive connector using a service account."""
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import io


SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

EXPORTABLE_MIME_TYPES = {
    "application/vnd.google-apps.spreadsheet": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsx",
    ),
    "application/vnd.google-apps.document": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".docx",
    ),
    "application/vnd.google-apps.presentation": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".pptx",
    ),
}


class DriveClient:
    def __init__(self, service_account_info: dict):
        creds = Credentials.from_service_account_info(service_account_info, scopes=SCOPES)
        self._service = build("drive", "v3", credentials=creds)

    def list_folder(self, folder_id: str, recursive: bool = False) -> list[dict]:
        """List files/folders inside a Drive folder."""
        results = []
        page_token = None
        while True:
            resp = (
                self._service.files()
                .list(
                    q=f"'{folder_id}' in parents and trashed = false",
                    fields="nextPageToken, files(id, name, mimeType, modifiedTime, size)",
                    pageToken=page_token,
                    pageSize=100,
                )
                .execute()
            )
            items = resp.get("files", [])
            results.extend(items)
            if recursive:
                for item in items:
                    if item["mimeType"] == "application/vnd.google-apps.folder":
                        results.extend(self.list_folder(item["id"], recursive=True))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return results

    def search(self, query: str, parent_folder_id: str | None = None) -> list[dict]:
        """Full-text search within Drive (optionally scoped to a folder tree)."""
        q_parts = [f"fullText contains '{query}'", "trashed = false"]
        if parent_folder_id:
            q_parts.append(f"'{parent_folder_id}' in parents")
        resp = (
            self._service.files()
            .list(
                q=" and ".join(q_parts),
                fields="files(id, name, mimeType, modifiedTime, webViewLink)",
                pageSize=50,
            )
            .execute()
        )
        return resp.get("files", [])

    def get_file_metadata(self, file_id: str) -> dict:
        return (
            self._service.files()
            .get(fileId=file_id, fields="id, name, mimeType, modifiedTime, size, webViewLink, parents")
            .execute()
        )

    def download_file(self, file_id: str, mime_type: str) -> bytes:
        """Download a file; exports Google Workspace files to Office format."""
        if mime_type in EXPORTABLE_MIME_TYPES:
            export_mime, _ = EXPORTABLE_MIME_TYPES[mime_type]
            request = self._service.files().export_media(fileId=file_id, mimeType=export_mime)
        else:
            request = self._service.files().get_media(fileId=file_id)
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buffer.getvalue()

    def read_text_file(self, file_id: str, mime_type: str) -> str:
        """Download and decode a plain-text or exportable file as a string."""
        if mime_type == "application/vnd.google-apps.document":
            request = self._service.files().export_media(fileId=file_id, mimeType="text/plain")
        elif mime_type == "text/plain" or mime_type.startswith("text/"):
            request = self._service.files().get_media(fileId=file_id)
        else:
            raise ValueError(f"Cannot read mime type {mime_type} as text")
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buffer.getvalue().decode("utf-8", errors="replace")
