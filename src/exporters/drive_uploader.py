"""Google Drive upload helper.

Requires a Google Cloud project OAuth client (Desktop) credentials JSON.
Place credentials file path in env var GOOGLE_APPLICATION_CREDENTIALS or
pass explicitly.

Scopes: drive.file (create & access files created by the app) by default.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional
import mimetypes
import os

from google.oauth2 import service_account  # type: ignore
from googleapiclient.discovery import build  # type: ignore
from googleapiclient.http import MediaFileUpload  # type: ignore

DEFAULT_SCOPES = ["https://www.googleapis.com/auth/drive.file"]


def _get_credentials(credentials_path: str | None = None):
    path = credentials_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not path:
        raise ValueError("No Google credentials path provided")
    return service_account.Credentials.from_service_account_file(path, scopes=DEFAULT_SCOPES)


def upload_file(file_path: str | Path, folder_id: Optional[str] = None, credentials_path: str | None = None) -> str:
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(file_path)
    creds = _get_credentials(credentials_path)
    service = build('drive', 'v3', credentials=creds)
    mime_type, _ = mimetypes.guess_type(str(file_path))
    media = MediaFileUpload(str(file_path), mimetype=mime_type or 'text/csv', resumable=False)
    body = {"name": file_path.name}
    if folder_id:
        body["parents"] = [folder_id]
    file = service.files().create(body=body, media_body=media, fields='id, webViewLink, webContentLink').execute()
    return file['id']

__all__ = ["upload_file"]