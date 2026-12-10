"""OAuth login for the local CLI. Never log credential or token contents."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import gspread
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
ROOT = Path(__file__).resolve().parent.parent


class GoogleAuthError(Exception):
    pass


def config_path(name: str, default: str) -> Path:
    path = Path(os.getenv(name, default)).expanduser()
    return path if path.is_absolute() else ROOT / path


def save_token(path: Path, credentials: Credentials) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replacement and mode 0600, including the temporary file.
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.oauth-')
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(credentials.to_json())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def google_client():
    client_file = config_path('GOOGLE_OAUTH_CLIENT_FILE', 'credentials/oauth-client.json')
    token_file = config_path('GOOGLE_OAUTH_TOKEN_FILE', 'credentials/oauth-token.json')
    if not client_file.is_file():
        raise GoogleAuthError(f'OAuth client file not found: {client_file}')
    try:
        config = json.loads(client_file.read_text())
    except (ValueError, OSError):
        raise GoogleAuthError('Cannot read the OAuth client JSON file.') from None
    kind = 'installed' if 'installed' in config else 'web' if 'web' in config else None
    if not kind:
        raise GoogleAuthError('Expected a Google OAuth client JSON file (installed or web). This file type is not supported.')
    credentials = None
    if token_file.exists():
        try:
            credentials = Credentials.from_authorized_user_file(str(token_file), SCOPES)
        except (ValueError, OSError):
            raise GoogleAuthError('Cannot read the OAuth token. Delete the configured token file and authorize again.') from None
        # Do not reuse tokens after switching Google OAuth client IDs.
        if credentials.client_id != config[kind].get('client_id') or not credentials.has_scopes(SCOPES):
            credentials = None
    if credentials and not credentials.valid and credentials.refresh_token:
        try:
            credentials.refresh(Request())
        except RefreshError:
            credentials = None
    if not credentials or not credentials.valid:
        if os.getenv('JOB_SEARCH_HEADLESS', 'true').lower() == 'true':
            raise GoogleAuthError('Google authorization needs renewal by the site owner. Search remains available; saving is unavailable.')
        if kind == 'web':
            print('For a Web OAuth client, configure this redirect URI in Google Cloud: http://localhost:8765/')
            port = 8765
        else:
            port = 0
        flow = InstalledAppFlow.from_client_config(config, SCOPES, autogenerate_code_verifier=True)
        try:
            credentials = flow.run_local_server(
                host='localhost', bind_addr='127.0.0.1', port=port, open_browser=True,
                timeout_seconds=180, prompt='consent',
                authorization_prompt_message='Select your Google account and authorize in the browser (up to 180 seconds).',
                success_message='Authorization complete. You may close this page and return to the terminal.')
        except Exception:
            raise GoogleAuthError('Google authorization did not complete. Check the browser message, test users, redirect URI, and local port, then retry.') from None
    save_token(token_file, credentials)
    client = gspread.authorize(credentials)
    if os.getenv('JOB_SEARCH_HEADLESS', 'true').lower() == 'true':
        client.set_timeout((10, 30))
    return client
