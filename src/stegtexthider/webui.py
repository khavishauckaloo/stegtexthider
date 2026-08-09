"""
stegtexthider.webui
====================

A minimal, dependency-free local web UI for stegtexthider. Exposes the
same encode / decode / has_hidden_data functionality available in the
library and CLI, through a single-page browser interface — with no
extra pip dependencies (pure standard library `http.server`).

Launch with:
    stegtexthider --web-ui
    stegtexthider --web-ui --port 8765
    stegtexthider --web-ui --host 0.0.0.0 --port 8765   # advanced/LAN use, see warning below

By default the server only binds to 127.0.0.1 (localhost) — not
reachable from other devices — since the page handles secret messages
and passwords. Binding to any other host is possible but not
recommended unless you understand the exposure it creates.
"""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .core import (
    encode_message,
    decode_message,
    has_hidden_data,
    StegoError,
    NoHiddenDataError,
    WrongPasswordError,
)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


# --------------------------------------------------------------------------
# Single-page front end (dark, hacker-terminal styled). Pure HTML/CSS/JS,
# no external assets, no CDN — everything needed is inlined below so the
# UI works fully offline.
# --------------------------------------------------------------------------

_HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>stegtexthider :: web console</title>
<style>
  :root {
    --bg: #050a14;
    --panel: #0a1428;
    --panel-border: #14335c;
    --accent: #29e0ff;
    --accent-dim: #1080a0;
    --text: #c9e8ff;
    --text-dim: #5f87ab;
    --green: #39ff88;
    --red: #ff5470;
    --amber: #ffcc66;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    min-height: 100vh;
    background:
      radial-gradient(circle at 15% 0%, #0c1c38 0%, transparent 45%),
      radial-gradient(circle at 85% 100%, #081428 0%, transparent 40%),
      var(--bg);
    color: var(--text);
    font-family: "Fira Code", "JetBrains Mono", "Courier New", monospace;
    padding: 24px 16px 64px;
  }
  .scanlines {
    pointer-events: none;
    position: fixed; inset: 0;
    background: repeating-linear-gradient(
      to bottom, rgba(41, 224, 255, 0.025) 0px, rgba(41, 224, 255, 0.025) 1px,
      transparent 1px, transparent 3px
    );
    z-index: 999;
  }
  .wrap { max-width: 780px; margin: 0 auto; }
  header { margin-bottom: 28px; }
  .brand {
    font-size: 1.6rem;
    letter-spacing: 1px;
    color: var(--accent);
    text-shadow: 0 0 12px rgba(41, 224, 255, 0.55);
  }
  .brand .caret {
    display: inline-block;
    animation: blink 1s step-end infinite;
  }
  @keyframes blink { 50% { opacity: 0; } }
  .subtitle { color: var(--text-dim); margin-top: 6px; font-size: 0.85rem; }

  .tabs { display: flex; gap: 2px; margin-bottom: 0; }
  .tab {
    flex: 1;
    text-align: center;
    padding: 10px 8px;
    background: #08132a;
    border: 1px solid var(--panel-border);
    border-bottom: none;
    color: var(--text-dim);
    cursor: pointer;
    letter-spacing: 1px;
    font-size: 0.85rem;
    user-select: none;
  }
  .tab.active {
    color: var(--accent);
    background: var(--panel);
    box-shadow: inset 0 2px 0 var(--accent);
  }

  .panel {
    background: var(--panel);
    border: 1px solid var(--panel-border);
    padding: 22px;
    box-shadow: 0 0 30px rgba(20, 51, 92, 0.35);
    display: none;
  }
  .panel.active { display: block; }

  label {
    display: block;
    font-size: 0.78rem;
    letter-spacing: 0.5px;
    color: var(--accent-dim);
    margin: 16px 0 6px;
  }
  label:first-of-type { margin-top: 0; }
  .hint { color: var(--text-dim); font-size: 0.72rem; margin-top: 4px; }

  textarea, input[type="text"], input[type="password"] {
    width: 100%;
    background: #030814;
    border: 1px solid var(--panel-border);
    color: var(--text);
    padding: 10px 12px;
    font-family: inherit;
    font-size: 0.9rem;
    resize: vertical;
    outline: none;
  }
  textarea:focus, input:focus {
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent-dim);
  }
  textarea { min-height: 90px; }
  textarea.mono-result { min-height: 110px; color: var(--green); }

  .pw-row { position: relative; }
  .pw-row input { padding-right: 70px; }
  .pw-toggle {
    position: absolute;
    right: 6px; top: 6px;
    background: none;
    border: 1px solid var(--panel-border);
    color: var(--text-dim);
    font-size: 0.7rem;
    padding: 6px 8px;
    cursor: pointer;
  }
  .pw-toggle:hover { color: var(--accent); border-color: var(--accent); }

  .row { display: flex; gap: 10px; flex-wrap: wrap; }
  .row > * { flex: 1; }

  button.primary {
    margin-top: 20px;
    width: 100%;
    padding: 12px;
    background: linear-gradient(180deg, #103a5c, #0a2540);
    border: 1px solid var(--accent);
    color: var(--accent);
    letter-spacing: 1px;
    font-family: inherit;
    font-size: 0.9rem;
    cursor: pointer;
    text-transform: uppercase;
  }
  button.primary:hover {
    background: linear-gradient(180deg, #154a72, #0d2d4d);
    box-shadow: 0 0 14px rgba(41, 224, 255, 0.35);
  }
  button.primary:disabled { opacity: 0.5; cursor: default; }

  button.ghost {
    background: none;
    border: 1px solid var(--panel-border);
    color: var(--text-dim);
    padding: 8px 12px;
    font-family: inherit;
    font-size: 0.75rem;
    cursor: pointer;
  }
  button.ghost:hover { color: var(--accent); border-color: var(--accent); }

  .result-block { margin-top: 18px; }
  .result-actions { display: flex; gap: 8px; margin-top: 8px; }

  .status {
    margin-top: 14px;
    padding: 10px 12px;
    font-size: 0.82rem;
    border-left: 3px solid transparent;
    display: none;
    white-space: pre-wrap;
  }
  .status.ok { display: block; border-color: var(--green); color: var(--green); background: rgba(57, 255, 136, 0.06); }
  .status.err { display: block; border-color: var(--red); color: var(--red); background: rgba(255, 84, 112, 0.06); }
  .status.info { display: block; border-color: var(--amber); color: var(--amber); background: rgba(255, 204, 102, 0.06); }

  .filebtn-wrap { margin-top: 10px; }
  input[type="file"] { display: none; }

  footer {
    max-width: 780px; margin: 30px auto 0;
    color: var(--text-dim); font-size: 0.72rem; text-align: center;
    letter-spacing: 0.5px;
  }
</style>
</head>
<body>
<div class="scanlines"></div>
<div class="wrap">
  <header>
    <div class="brand">&gt; stegtexthider<span class="caret">_</span></div>
    <div class="subtitle">local web console — AES-256-GCM · zlib compressed · invisible-character text steganography</div>
  </header>

  <div class="tabs">
    <div class="tab active" data-tab="encode">[ ENCODE ]</div>
    <div class="tab" data-tab="decode">[ DECODE ]</div>
    <div class="tab" data-tab="check">[ CHECK ]</div>
  </div>

  <!-- ENCODE PANEL -->
  <div class="panel active" id="panel-encode">
    <label for="enc-cover">Cover text (optional)</label>
    <textarea id="enc-cover" placeholder="The visible text a third party will actually see. Leave blank if you don't need one."></textarea>
    <div class="hint">This is what's shown when the result is opened/read — the secret rides invisibly alongside it.</div>

    <label for="enc-message">Secret message</label>
    <textarea id="enc-message" placeholder="The secret you want to hide"></textarea>

    <label for="enc-password">Password</label>
    <div class="pw-row">
      <input type="password" id="enc-password" placeholder="Password used to encrypt the message">
      <button class="pw-toggle" data-target="enc-password">SHOW</button>
    </div>
    <div class="hint">Case-sensitive. The exact same password is required to decode later — there's no recovery.</div>

    <button class="primary" id="enc-submit">Hide message</button>
    <div class="status" id="enc-status"></div>

    <div class="result-block" id="enc-result-block" style="display:none;">
      <label>Result — stego text</label>
      <textarea class="mono-result" id="enc-result" readonly></textarea>
      <div class="hint">Contains invisible characters. If you're sending this to someone else or posting it anywhere, <strong>download it and share the file</strong> — pasting the raw text into a chat/post box risks the platform silently stripping the invisible characters. Clipboard copy is fine for pasting on the <em>same device</em> (e.g. into your own file).</div>
      <div class="result-actions">
        <button class="ghost" id="enc-download">Download .txt (recommended for sharing)</button>
        <button class="ghost" id="enc-copy">Copy to clipboard</button>
      </div>
    </div>
  </div>

  <!-- DECODE PANEL -->
  <div class="panel" id="panel-decode">
    <label for="dec-stego">Stego text</label>
    <textarea id="dec-stego" placeholder="Paste the stego text here, or (recommended) upload the .txt file below"></textarea>
    <div class="hint">If you received this as a file, upload it directly rather than copy-pasting its contents from wherever it was sent — copying out of a chat/email UI can lose invisible characters the same way posting them does.</div>
    <div class="filebtn-wrap">
      <button class="ghost" id="dec-upload-btn">Upload .txt file (recommended)</button>
      <input type="file" id="dec-upload" accept=".txt,text/plain">
    </div>

    <label for="dec-password">Password</label>
    <div class="pw-row">
      <input type="password" id="dec-password" placeholder="Password used at encode time">
      <button class="pw-toggle" data-target="dec-password">SHOW</button>
    </div>

    <button class="primary" id="dec-submit">Reveal message</button>
    <div class="status" id="dec-status"></div>

    <div class="result-block" id="dec-result-block" style="display:none;">
      <label>Result — decoded message</label>
      <textarea class="mono-result" id="dec-result" readonly></textarea>
      <div class="result-actions">
        <button class="ghost" id="dec-copy">Copy to clipboard</button>
      </div>
    </div>
  </div>

  <!-- CHECK PANEL -->
  <div class="panel" id="panel-check">
    <label for="chk-stego">Text to check</label>
    <textarea id="chk-stego" placeholder="Paste any text — check whether it contains a hidden payload at all (no password needed)"></textarea>
    <div class="filebtn-wrap">
      <button class="ghost" id="chk-upload-btn">Upload .txt file</button>
      <input type="file" id="chk-upload" accept=".txt,text/plain">
    </div>

    <button class="primary" id="chk-submit">Check for hidden data</button>
    <div class="status" id="chk-status"></div>
  </div>

</div>

<footer>
  stegtexthider — running locally, nothing leaves this machine.
</footer>

<script>
  // --- tabs ---
  document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
      tab.classList.add('active');
      document.getElementById('panel-' + tab.dataset.tab).classList.add('active');
    });
  });

  // --- password show/hide ---
  document.querySelectorAll('.pw-toggle').forEach(btn => {
    btn.addEventListener('click', () => {
      const input = document.getElementById(btn.dataset.target);
      const showing = input.type === 'text';
      input.type = showing ? 'password' : 'text';
      btn.textContent = showing ? 'SHOW' : 'HIDE';
    });
  });

  function setStatus(id, kind, msg) {
    const el = document.getElementById(id);
    el.className = 'status ' + kind;
    el.textContent = msg;
  }
  function clearStatus(id) {
    const el = document.getElementById(id);
    el.className = 'status';
    el.textContent = '';
  }

  async function postJSON(path, body) {
    const resp = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || 'Request failed.');
    }
    return data;
  }

  // --- ENCODE ---
  document.getElementById('enc-submit').addEventListener('click', async () => {
    clearStatus('enc-status');
    document.getElementById('enc-result-block').style.display = 'none';
    const cover = document.getElementById('enc-cover').value;
    const message = document.getElementById('enc-message').value;
    const password = document.getElementById('enc-password').value;

    if (!message) { setStatus('enc-status', 'err', 'Error: secret message is required.'); return; }
    if (!password) { setStatus('enc-status', 'err', 'Error: password is required.'); return; }

    try {
      const data = await postJSON('/api/encode', { cover, message, password });
      document.getElementById('enc-result').value = data.stego_text;
      document.getElementById('enc-result-block').style.display = 'block';
      setStatus('enc-status', 'ok', 'Done. Message hidden successfully.');
    } catch (e) {
      setStatus('enc-status', 'err', 'Error: ' + e.message);
    }
  });

  document.getElementById('enc-copy').addEventListener('click', async () => {
    const text = document.getElementById('enc-result').value;
    try {
      await navigator.clipboard.writeText(text);
      setStatus('enc-status', 'ok', 'Copied to clipboard.');
    } catch (e) {
      setStatus('enc-status', 'err', 'Could not access clipboard: ' + e.message);
    }
  });

  document.getElementById('enc-download').addEventListener('click', () => {
    const text = document.getElementById('enc-result').value;
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'stego.txt';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    URL.revokeObjectURL(url);
  });

  // --- DECODE ---
  document.getElementById('dec-upload-btn').addEventListener('click', () => {
    document.getElementById('dec-upload').click();
  });
  document.getElementById('dec-upload').addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => { document.getElementById('dec-stego').value = reader.result; };
    reader.readAsText(file);
  });

  document.getElementById('dec-submit').addEventListener('click', async () => {
    clearStatus('dec-status');
    document.getElementById('dec-result-block').style.display = 'none';
    const stego_text = document.getElementById('dec-stego').value;
    const password = document.getElementById('dec-password').value;

    if (!stego_text) { setStatus('dec-status', 'err', 'Error: stego text is required.'); return; }
    if (!password) { setStatus('dec-status', 'err', 'Error: password is required.'); return; }

    try {
      const data = await postJSON('/api/decode', { stego_text, password });
      document.getElementById('dec-result').value = data.message;
      document.getElementById('dec-result-block').style.display = 'block';
      setStatus('dec-status', 'ok', 'Done. Message revealed successfully.');
    } catch (e) {
      setStatus('dec-status', 'err', 'Error: ' + e.message);
    }
  });

  document.getElementById('dec-copy').addEventListener('click', async () => {
    const text = document.getElementById('dec-result').value;
    try {
      await navigator.clipboard.writeText(text);
      setStatus('dec-status', 'ok', 'Copied to clipboard.');
    } catch (e) {
      setStatus('dec-status', 'err', 'Could not access clipboard: ' + e.message);
    }
  });

  // --- CHECK ---
  document.getElementById('chk-upload-btn').addEventListener('click', () => {
    document.getElementById('chk-upload').click();
  });
  document.getElementById('chk-upload').addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => { document.getElementById('chk-stego').value = reader.result; };
    reader.readAsText(file);
  });

  document.getElementById('chk-submit').addEventListener('click', async () => {
    clearStatus('chk-status');
    const stego_text = document.getElementById('chk-stego').value;
    if (!stego_text) { setStatus('chk-status', 'err', 'Error: text to check is required.'); return; }

    try {
      const data = await postJSON('/api/check', { stego_text });
      if (data.has_hidden_data) {
        setStatus('chk-status', 'ok', 'Hidden data detected in this text (password not checked).');
      } else {
        setStatus('chk-status', 'info', 'No hidden data found in this text.');
      }
    } catch (e) {
      setStatus('chk-status', 'err', 'Error: ' + e.message);
    }
  });
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# HTTP handler
# --------------------------------------------------------------------------

class _Handler(BaseHTTPRequestHandler):
    server_version = "stegtexthider-webui/1.0"

    def log_message(self, fmt, *args):
        # Silence default request logging to keep the terminal clean;
        # errors are still surfaced to the browser via JSON responses.
        pass

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self):
        body = _HTML_PAGE.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ('/', ''):
            self._send_html()
        else:
            self._send_json(404, {"error": "Not found."})

    def do_POST(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
            raw = self.rfile.read(length) if length else b''
            body = json.loads(raw) if raw else {}
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid JSON request body."})
            return

        if self.path == '/api/encode':
            self._handle_encode(body)
        elif self.path == '/api/decode':
            self._handle_decode(body)
        elif self.path == '/api/check':
            self._handle_check(body)
        else:
            self._send_json(404, {"error": "Not found."})

    def _handle_encode(self, body):
        cover = body.get('cover') or ''
        message = body.get('message') or ''
        password = body.get('password') or ''
        try:
            stego_text = encode_message(cover, message, password)
            self._send_json(200, {"stego_text": stego_text})
        except (StegoError, ValueError, TypeError) as exc:
            self._send_json(400, {"error": str(exc)})

    def _handle_decode(self, body):
        stego_text = body.get('stego_text') or ''
        password = body.get('password') or ''
        try:
            message = decode_message(stego_text, password)
            self._send_json(200, {"message": message})
        except NoHiddenDataError as exc:
            self._send_json(400, {"error": str(exc), "error_type": "no_hidden_data"})
        except WrongPasswordError as exc:
            self._send_json(400, {"error": str(exc), "error_type": "wrong_password"})
        except TypeError as exc:
            self._send_json(400, {"error": str(exc)})

    def _handle_check(self, body):
        stego_text = body.get('stego_text') or ''
        try:
            found = has_hidden_data(stego_text)
            self._send_json(200, {"has_hidden_data": found})
        except TypeError as exc:
            self._send_json(400, {"error": str(exc)})


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, open_browser: bool = True):
    """Start the local web UI server and block until interrupted (Ctrl+C)."""
    server = ThreadingHTTPServer((host, port), _Handler)
    url = f"http://{host}:{port}/"

    print(f"stegtexthider web UI running at {url}")
    if host not in ("127.0.0.1", "localhost"):
        print(f"WARNING: bound to '{host}' instead of localhost — this may be "
              f"reachable from other devices on your network. Only do this if "
              f"you understand the exposure (this page handles secrets/passwords).")
    print("Press Ctrl+C to stop.")

    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass  # non-fatal if no browser is available (e.g. headless server)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down web UI.")
    finally:
        server.server_close()
