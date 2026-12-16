"""Railway's public Chroma gateway must fail closed and hide the backend."""
import shutil
import socket
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest


ROOT = Path(__file__).resolve().parents[1]
GATEWAY = ROOT / "deploy" / "paas" / "railway-chroma-gateway"


def test_gateway_requires_a_long_random_token_before_starting():
    entrypoint = (GATEWAY / "entrypoint.sh").read_text()

    assert '"${CHROMA_GATEWAY_TOKEN:?CHROMA_GATEWAY_TOKEN is required}"' in entrypoint
    assert '"${#CHROMA_GATEWAY_TOKEN}" -ne 64' in entrypoint
    assert "*[!0123456789abcdefABCDEF]*" in entrypoint
    assert "nginx -t" in entrypoint


def test_gateway_denies_requests_unless_bearer_token_matches():
    config = (GATEWAY / "nginx.conf.template").read_text()

    assert "map $http_authorization $chroma_gateway_authorized" in config
    assert "default 0;" in config
    assert '"~^Bearer __CHROMA_GATEWAY_TOKEN__$" 1;' in config
    assert "if ($chroma_gateway_authorized = 0)" in config
    assert "return 401;" in config


def test_only_health_probe_bypasses_auth_and_contains_no_database_data():
    config = (GATEWAY / "nginx.conf.template").read_text()

    assert "location = /health" in config
    assert 'return 200 "ok\\n";' in config
    assert "location / {" in config
    assert config.index("location = /health") < config.index("location / {")


def test_gateway_forwards_to_private_chroma_and_does_not_forward_token():
    config = (GATEWAY / "nginx.conf.template").read_text()

    assert "proxy_pass http://__CHROMA_UPSTREAM_HOST__:__CHROMA_UPSTREAM_PORT__;" in config
    assert 'proxy_set_header Authorization "";' in config
    assert "listen 8080;" in config


def test_gateway_and_chroma_use_separate_service_directories():
    gateway_dockerfile = (GATEWAY / "Dockerfile").read_text()
    chroma_dockerfile = (ROOT / "deploy" / "paas" / "railway-chroma" / "Dockerfile").read_text()

    assert "EXPOSE 8080" in gateway_dockerfile
    assert "EXPOSE 8000" in chroma_dockerfile
    assert "/chroma/chroma" in chroma_dockerfile


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker is required for the gateway smoke test")
def test_gateway_docker_runtime_rejects_missing_token_and_forwards_authorized_request():
    """Run the built image to exercise real Nginx auth and proxy behavior in CI."""
    image = f"chroma-gateway-test:{uuid.uuid4().hex}"
    container = f"chroma-gateway-test-{uuid.uuid4().hex[:12]}"
    test_token = "b" * 64

    subprocess.run(
        ["docker", "build", "--tag", image, "--file", str(GATEWAY / "Dockerfile"), str(GATEWAY)],
        check=True,
        capture_output=True,
        text=True,
        timeout=300,
    )

    class BackendHandler(BaseHTTPRequestHandler):
        def log_message(self, _format, *_args):
            pass

        def do_GET(self):
            if self.headers.get("Authorization") is None:
                self.send_response(200)
                body = b"backend-saw-no-authorization"
            else:
                self.send_response(500)
                body = b"gateway-forwarded-authorization"
            self.end_headers()
            self.wfile.write(body)

    upstream = ThreadingHTTPServer(("0.0.0.0", 0), BackendHandler)
    upstream_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
    upstream_thread.start()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        gateway_port = sock.getsockname()[1]

    base_url = f"http://127.0.0.1:{gateway_port}"
    try:
        subprocess.run(
            [
                "docker", "run", "--detach", "--rm", "--name", container,
                "--publish", f"127.0.0.1:{gateway_port}:8080",
                "--add-host=host.docker.internal:host-gateway",
                "--env", f"CHROMA_GATEWAY_TOKEN={test_token}",
                "--env", "CHROMA_UPSTREAM_HOST=host.docker.internal",
                "--env", f"CHROMA_UPSTREAM_PORT={upstream.server_port}",
                image,
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )

        deadline = time.monotonic() + 20
        while True:
            try:
                with urlopen(f"{base_url}/health", timeout=1) as response:
                    assert response.status == 200
                    assert response.read() == b"ok\n"
                    break
            except (OSError, URLError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)

        def get(path, token=None):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            request = Request(f"{base_url}{path}", headers=headers)
            try:
                with urlopen(request, timeout=5) as response:
                    return response.status, response.read()
            except HTTPError as exc:
                return exc.code, exc.read()

        assert get("/api/v2/auth/identity")[0] == 401
        assert get("/api/v2/auth/identity", "wrong-token")[0] == 401
        assert get("/api/v2/auth/identity", test_token) == (
            200,
            b"backend-saw-no-authorization",
        )
    finally:
        subprocess.run(
            ["docker", "rm", "--force", container],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        subprocess.run(
            ["docker", "image", "rm", "--force", image],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        upstream.shutdown()
        upstream.server_close()
        upstream_thread.join(timeout=2)
