"""The web server, tested over real HTTP on a random local port."""

import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from stegtexthider import webui


@pytest.fixture(scope="module")
def port():
    server = ThreadingHTTPServer(("127.0.0.1", 0), webui._Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()
    server.server_close()


def request(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request(method, path, body, headers or {})
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response, data


def post(port, path, payload, **headers):
    body = payload if isinstance(payload, (str, bytes)) else json.dumps(payload)
    headers = {"Content-Type": "application/json", **headers}
    response, data = request(port, "POST", path, body, headers)
    return response.status, json.loads(data)


def test_page_and_icon(port):
    response, data = request(port, "GET", "/")
    assert response.status == 200 and b"stegtexthider" in data
    assert response.getheader("Cache-Control") == "no-store"
    assert response.getheader("X-Frame-Options") == "DENY"
    # The tab icon is written into the page, so there is no icon file to serve.
    assert b'<link rel="icon" href="data:image/svg+xml,' in data
    assert request(port, "GET", "/favicon.png")[0].status == 404
    assert request(port, "GET", "/../cli.py")[0].status == 404


def test_page_loads_nothing_from_the_internet():
    assert "src=\"http" not in webui._HTML_PAGE
    assert "@import" not in webui._HTML_PAGE


def test_encode_decode_check(port):
    status, data = post(port, "/api/encode", {"cover": "a b", "message": "m", "password": "p"})
    assert status == 200
    stego = data["stego_text"]
    assert post(port, "/api/decode", {"stego_text": stego, "password": "p"}) == (200, {"message": "m"})
    assert post(port, "/api/check", {"stego_text": stego})[1]["has_hidden_data"] is True
    checked = post(port, "/api/check", {"stego_text": "a\u200bb"})[1]
    assert checked == {"has_hidden_data": False, "invisible_count": 1}


@pytest.mark.parametrize("path,payload", [
    ("/api/encode", {}),
    ("/api/encode", {"message": 5, "password": "p"}),
    ("/api/encode", {"cover": "a\u2063", "message": "m", "password": "p"}),
    ("/api/decode", {"stego_text": "plain", "password": "p"}),
    ("/api/decode", {"stego_text": 5, "password": "p"}),
    ("/api/check", {"stego_text": 5}),
    ("/api/encode", "not json"),
    ("/api/encode", "[1, 2]"),
])
def test_bad_input(port, path, payload):
    status, data = post(port, path, payload)
    assert status == 400 and data["error"]


def test_unknown_path(port):
    assert post(port, "/api/nothing", {})[0] == 404


def test_other_web_sites_are_refused(port):
    assert post(port, "/api/check", {}, Host="evil.example")[0] == 403
    assert request(port, "GET", "/", headers={"Host": "evil.example"})[0].status == 403
    assert post(port, "/api/check", {}, **{"Content-Type": "text/plain"})[0] == 415


@pytest.mark.parametrize("length,status", [("-1", 400), ("abc", 400), ("999999999", 413)])
def test_bad_content_length(port, length, status):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.putrequest("POST", "/api/check")
    conn.putheader("Content-Type", "application/json")
    conn.putheader("Content-Length", length)
    conn.endheaders()
    assert conn.getresponse().status == status
    conn.close()


@pytest.mark.parametrize("host", ["127.0.0.1", "0.0.0.0"])
def test_run_server_starts_and_stops(monkeypatch, capsys, host):
    opened = []
    monkeypatch.setattr(webui.webbrowser, "open", opened.append)

    def stop(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", stop)
    webui.run_server(host=host, port=0)
    output = capsys.readouterr().out
    assert opened and "Shutting down" in output
    assert ("WARNING" in output) == (host == "0.0.0.0")
    assert ":0/" not in output
