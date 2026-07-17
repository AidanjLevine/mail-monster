import json
from collections.abc import Callable
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.settings.basic",
    "https://www.googleapis.com/auth/gmail.modify",
]


class AuthError(Exception):
    pass


def _cached_token_scopes(token_path: str) -> set[str] | None:
    try:
        data = json.loads(Path(token_path).read_text())
    except (json.JSONDecodeError, OSError):
        return None
    scopes = data.get("scopes")
    return set(scopes) if scopes else None


def _has_required_scopes(token_path: str) -> bool:
    granted = _cached_token_scopes(token_path)
    return granted is not None and set(SCOPES).issubset(granted)


def get_credentials(
    credentials_path: str = "credentials.json",
    token_path: str = "token.json",
    progress_callback: Callable[[str], None] | None = None,
) -> Credentials:
    def notify(message: str) -> None:
        if progress_callback:
            progress_callback(message)

    token_file = Path(token_path)
    creds = None

    if token_file.exists():
        if _has_required_scopes(token_path):
            creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
        else:
            notify(
                "Cached token is missing a permission this tool now needs "
                "(gmail.settings.basic). Re-authorizing..."
            )

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_file.write_text(creds.to_json())
            return creds
        except RefreshError:
            raise AuthError(
                "Your saved Gmail token has expired or been revoked. "
                "Delete token.json and re-run this tool to re-authorize."
            )

    creds = _run_auth_flow(credentials_path)
    token_file.write_text(creds.to_json())
    return creds


def _run_auth_flow(credentials_path: str) -> Credentials:
    credentials_file = Path(credentials_path)
    if not credentials_file.exists():
        raise AuthError(
            f"Could not find {credentials_path}. Download a Desktop-app OAuth client "
            "from Google Cloud Console and save it as credentials.json in the project "
            "root. See README.md for setup steps."
        )

    try:
        flow = InstalledAppFlow.from_client_secrets_file(str(credentials_file), SCOPES)
        return flow.run_local_server(port=0)
    except json.JSONDecodeError:
        raise AuthError(f"{credentials_path} is not valid JSON. Re-download it from Google Cloud Console.")
    except KeyError:
        raise AuthError(
            f"{credentials_path} does not look like a Desktop-app OAuth client. Create "
            "an 'installed' (Desktop app) OAuth client in Google Cloud Console and "
            "re-download it."
        )


def build_gmail_service(credentials: Credentials):
    return build("gmail", "v1", credentials=credentials)


def get_service(
    credentials_path: str = "credentials.json",
    token_path: str = "token.json",
    progress_callback: Callable[[str], None] | None = None,
):
    credentials = get_credentials(credentials_path, token_path, progress_callback)
    return build_gmail_service(credentials)
