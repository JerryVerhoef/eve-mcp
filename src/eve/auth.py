import base64
import hashlib
import json
import secrets
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import httpx


def is_token_expired(token: dict, buffer_seconds: int = 60) -> bool:
    """Returns True if token expires within buffer_seconds."""
    return time.time() >= token["expires_at"] - buffer_seconds


def save_token(token: dict, path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(token, f)


def load_token(path: str) -> dict | None:
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


async def refresh_access_token(
    refresh_token: str,
    client_id: str,
    client_secret: str,
    token_url: str,
) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        response.raise_for_status()
        data = response.json()
        data["expires_at"] = time.time() + data["expires_in"]
        return data


def _generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def build_auth_url(
    client_id: str,
    callback_url: str,
    scopes: list[str],
    sso_url: str,
) -> tuple[str, str]:
    verifier, challenge = _generate_pkce_pair()
    state = secrets.token_urlsafe(16)
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": callback_url,
        "scope": " ".join(scopes),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = f"{sso_url}/authorize?{urllib.parse.urlencode(params)}"
    return url, verifier


async def exchange_code_for_token(
    code: str,
    verifier: str,
    client_id: str,
    client_secret: str,
    token_url: str,
) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            token_url,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": "http://localhost:8080/callback",
                "client_id": client_id,
                "client_secret": client_secret,
                "code_verifier": verifier,
            },
        )
        response.raise_for_status()
        data = response.json()
        data["expires_at"] = time.time() + data["expires_in"]
        return data


def _run_callback_server(port: int) -> str:
    """Starts a temporary HTTP server to capture the OAuth2 callback code."""
    received_code = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            if "code" in params:
                received_code.append(params["code"][0])
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorization complete. You can close this window.")

        def log_message(self, format, *args):
            pass  # suppress output

    server = HTTPServer(("localhost", port), Handler)
    server.handle_request()
    server.server_close()
    return received_code[0] if received_code else ""


async def run_initial_auth_flow(
    client_id: str,
    client_secret: str,
    callback_url: str,
    scopes: list[str],
    sso_url: str,
    token_url: str,
    token_path: str,
) -> dict:
    """Full first-time OAuth2 flow. Opens browser, waits for callback, saves token."""
    port = int(urllib.parse.urlparse(callback_url).port or 8080)
    url, verifier = build_auth_url(client_id, callback_url, scopes, sso_url)

    print(f"Opening browser for EVE SSO login...")
    webbrowser.open(url)

    print(f"Waiting for callback on port {port}...")
    code = _run_callback_server(port)

    if not code:
        raise RuntimeError("No authorization code received from EVE SSO callback.")

    token = await exchange_code_for_token(code, verifier, client_id, client_secret, token_url)
    save_token(token, token_path)
    print("Authentication successful. Token saved.")
    return token
