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
from .scan import scan_text

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_REQUEST_BYTES = 5 * 1024 * 1024


# --------------------------------------------------------------------------
# Single-page front end (dark, amethyst). Pure HTML/CSS/JS,
# no external assets, no CDN — everything needed is inlined below so the
# UI works fully offline.
# --------------------------------------------------------------------------

_HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>stegtexthider</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'><rect x='1.5' y='1.5' width='45' height='45' rx='11' fill='%231e1e1e' stroke='%23e5e7eb' stroke-width='3'/><g transform='translate(10.8 10.8) scale(1.1)' fill='none' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6' stroke='%23e5e7eb'/><path d='m8 12.5 2.5 2.5L8 17.5M13 17.5h3' stroke='%23c45cff'/></g></svg>">
<style>
  :root { --bg:#131313; --card:#181818; --fg:#eee; --mut:#a0a0a0; --line:#3f2a57; --ac:#c45cff; --ac2:#242424; --deep:#8b2fd0; --soft:rgba(196,92,255,.12); --on:#fff; color-scheme:dark; }
  * { box-sizing:border-box; }
  body { margin:0; min-height:100vh; background:radial-gradient(60rem 30rem at 100% -10%,rgba(196,92,255,.13),transparent 70%) no-repeat,var(--bg); color:var(--fg); font:1rem/1.65 "Liberation Mono",ui-monospace,Menlo,Consolas,monospace; }
  button, input, textarea { font-family:inherit; }
  .head { display:flex; align-items:center; gap:1rem; }
  .logo { width:3.4rem; height:3.4rem; flex:none; border-radius:13px; box-shadow:0 0 18px rgba(196,92,255,.3); }
  .brand::after { content:""; display:block; width:3.2rem; height:3px; margin-top:.4rem; border-radius:3px; background:linear-gradient(90deg,var(--ac),transparent); }
  :focus-visible { outline:2px solid var(--ac); outline-offset:3px; }
  .wrap { max-width:46rem; margin:0 auto; padding:2.5rem 1.25rem 1rem; }
  .brand { margin:0; color:#fff; font-size:clamp(1.9rem,6vw,2.6rem); line-height:1.1; letter-spacing:-.02em; }
  .subtitle { margin:.6rem 0 1.75rem; color:var(--mut); }
  .tabs { display:flex; gap:.45rem; margin-bottom:1rem; }
  .tab { padding:.45rem 1.1rem; background:none; border:1px solid transparent; border-radius:40px; color:var(--mut); font-size:.95rem; cursor:pointer; }
  .tab:hover { background:var(--ac2); border-color:var(--line); color:var(--fg); }
  .tab.active { background:var(--soft); border-color:var(--line); color:var(--ac); font-weight:700; box-shadow:inset 0 -3px var(--ac); }
  .panel { display:none; padding:1.4rem; background:linear-gradient(160deg,var(--soft),transparent 30%),var(--card); border:1px solid var(--line); border-radius:8px; }
  .panel.active { display:block; }
  label { display:block; margin:1.1rem 0 .4rem; font-size:.88rem; font-weight:700; }
  label:first-of-type { margin-top:0; }
  .hint { margin-top:.35rem; color:var(--mut); font-size:.78rem; }
  textarea, input[type="text"], input[type="password"] { width:100%; padding:.65rem .8rem; background:var(--bg); border:1px solid var(--line); border-radius:6px; color:var(--fg); font-size:.9rem; resize:vertical; }
  textarea:focus, input:focus { outline:none; border-color:var(--ac); box-shadow:0 0 0 3px var(--soft); }
  textarea { min-height:5.5rem; }
  .pw-row { position:relative; }
  .pw-row input { padding-right:5rem; }
  .pw-toggle { position:absolute; right:.35rem; top:50%; transform:translateY(-50%); }
  .primary, .ghost, .pw-toggle { border-radius:40px; border:1px solid var(--line); background:var(--card); color:var(--fg); font-weight:700; cursor:pointer; }
  .primary { margin-top:1.4rem; padding:.6rem 1.4rem; background:linear-gradient(135deg,var(--ac),var(--deep)); border-color:var(--ac); color:var(--on); }
  .primary:hover { box-shadow:0 8px 24px rgba(196,92,255,.32); }
  .ghost { padding:.45rem 1rem; font-size:.8rem; }
  .pw-toggle { padding:.2rem .7rem; font-size:.72rem; }
  .ghost:hover, .pw-toggle:hover { border-color:var(--ac); }
  .result-block { margin-top:1.1rem; }
  .result-actions, .filebtn-wrap { display:flex; flex-wrap:wrap; gap:.5rem; margin-top:.6rem; }
  .status { display:none; margin-top:1rem; padding:.6rem .8rem; border:1px solid var(--line); border-radius:6px; background:var(--ac2); font-size:.85rem; white-space:pre-wrap; }
  .status.ok, .status.info, .status.err { display:block; }
  .status.err { border-color:#8a4a4a; color:#f0b4b4; }
  #enc-status.ok, #dec-status.ok, #chk-status.ok { border-color:#4a8a5a; color:#b4f0c0; }
  #chk-status.info { border-color:#8a4a4a; color:#f0b4b4; }
  input[type="file"] { display:none; }
  footer { max-width:46rem; margin:2rem auto 0; padding:1.25rem 1.25rem 2.5rem; border-top:1px solid var(--line); color:var(--mut); font-size:.8rem; }
  footer a { color:var(--ac); }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="head"><svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48' class='logo' aria-hidden='true'><rect x='1.5' y='1.5' width='45' height='45' rx='11' fill='#1e1e1e' stroke='#e5e7eb' stroke-width='3'/><g transform='translate(10.8 10.8) scale(1.1)' fill='none' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'><path d='M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6' stroke='#e5e7eb'/><path d='m8 12.5 2.5 2.5L8 17.5M13 17.5h3' stroke='#c45cff'/></g></svg><h1 class="brand">stegtexthider</h1></div>
    <div class="subtitle">Hide a secret message inside ordinary text. It runs on your computer.</div>
  </header>

  <div class="tabs">
    <button type="button" class="tab active" data-tab="encode">Hide</button>
    <button type="button" class="tab" data-tab="decode">Reveal</button>
    <button type="button" class="tab" data-tab="check">Check</button>
  </div>

  <!-- ENCODE PANEL -->
  <div class="panel active" id="panel-encode">
    <label for="enc-cover">Normal text (optional)</label>
    <textarea id="enc-cover" placeholder="The text everyone can see, e.g. See you at lunch tomorrow."></textarea>
    <div class="hint">People see only this. Your secret travels inside it, unseen.</div>

    <label for="enc-message">Secret message</label>
    <textarea id="enc-message" placeholder="The secret you want to hide"></textarea>

    <label for="enc-password">Password</label>
    <div class="pw-row">
      <input type="password" id="enc-password" placeholder="Choose a strong password">
      <button class="pw-toggle" data-target="enc-password">Show</button>
    </div>
    <div class="hint">At least 8 characters, with a digit, an uppercase letter and a lowercase letter.</div>

    <label for="enc-confirm">Confirm password</label>
    <div class="pw-row">
      <input type="password" id="enc-confirm" placeholder="Type the same password again">
      <button class="pw-toggle" data-target="enc-confirm">Show</button>
    </div>
    <div class="hint">Keep it safe. A forgotten password cannot be recovered.</div>

    <button class="primary" id="enc-submit">Hide message</button>
    <div class="status" id="enc-status"></div>

    <div class="result-block" id="enc-result-block" style="display:none;">
      <label>Your text with the secret inside</label>
      <textarea class="mono-result" id="enc-result" readonly></textarea>
      <div class="hint">To send it, <strong>download the file and attach it</strong>. Many apps remove the hidden characters from pasted text.</div>
      <div class="result-actions">
        <button class="ghost" id="enc-download">Download file</button>
        <button class="ghost" id="enc-copy">Copy to clipboard</button>
      </div>
    </div>
  </div>

  <!-- DECODE PANEL -->
  <div class="panel" id="panel-decode">
    <label for="dec-stego">Text with a hidden message</label>
    <textarea id="dec-stego" placeholder="Upload the file below, or paste the text here"></textarea>
    <div class="hint">If you received a file, upload it. Copying and pasting can lose the hidden characters.</div>
    <div class="filebtn-wrap">
      <button class="ghost" id="dec-upload-btn">Upload file</button>
      <input type="file" id="dec-upload" accept=".txt,text/plain">
    </div>

    <label for="dec-password">Password</label>
    <div class="pw-row">
      <input type="password" id="dec-password" placeholder="The password used to hide it">
      <button class="pw-toggle" data-target="dec-password">Show</button>
    </div>

    <button class="primary" id="dec-submit">Reveal message</button>
    <div class="status" id="dec-status"></div>

    <div class="result-block" id="dec-result-block" style="display:none;">
      <label>Hidden message</label>
      <textarea class="mono-result" id="dec-result" readonly></textarea>
      <div class="result-actions">
        <button class="ghost" id="dec-copy">Copy to clipboard</button>
      </div>
    </div>
  </div>

  <!-- CHECK PANEL -->
  <div class="panel" id="panel-check">
    <label for="chk-stego">Text to check</label>
    <textarea id="chk-stego" placeholder="Paste any text to see if something is hidden in it. No password needed."></textarea>
    <div class="filebtn-wrap">
      <button class="ghost" id="chk-upload-btn">Upload file</button>
      <input type="file" id="chk-upload" accept=".txt,text/plain">
    </div>

    <button class="primary" id="chk-submit">Check for hidden data</button>
    <div class="status" id="chk-status"></div>
  </div>

</div>

<footer>
  Runs on your computer. Nothing is sent online. Made by <a href="https://khavishauckaloo.github.io/">Khavish Auckaloo</a>.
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
      btn.textContent = showing ? 'Show' : 'Hide';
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

    if (!message) { setStatus('enc-status', 'err', 'Please enter your secret message first.'); return; }
    if (!password) { setStatus('enc-status', 'err', 'Please enter a password.'); return; }
    if (password !== document.getElementById('enc-confirm').value) {
      setStatus('enc-status', 'err', 'The passwords you entered do not match. Please try again.');
      return;
    }

    if (password.length < 8 || !/[0-9]/.test(password) || !/\p{Lu}/u.test(password) || !/\p{Ll}/u.test(password)) {
      setStatus('enc-status', 'err', 'Your password must be at least 8 characters long and include at least one digit, one uppercase letter and one lowercase letter.');
      return;
    }
    try {
      const data = await postJSON('/api/encode', { cover, message, password });
      document.getElementById('enc-result').value = data.stego_text;
      document.getElementById('enc-result-block').style.display = 'block';
      setStatus('enc-status', 'ok', 'Your message has been hidden successfully.');
    } catch (e) {
      setStatus('enc-status', 'err', e.message);
    }
  });

  document.getElementById('enc-copy').addEventListener('click', async () => {
    const text = document.getElementById('enc-result').value;
    try {
      await navigator.clipboard.writeText(text);
      setStatus('enc-status', 'ok', 'Copied to the clipboard successfully.');
    } catch (e) {
      setStatus('enc-status', 'err', 'Unable to access the clipboard: ' + e.message);
    }
  });

  document.getElementById('enc-download').addEventListener('click', () => {
    const text = document.getElementById('enc-result').value;
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'message.txt';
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

    if (!stego_text) { setStatus('dec-status', 'err', 'Please paste the text or upload a file.'); return; }
    if (!password) { setStatus('dec-status', 'err', 'Please enter a password.'); return; }

    try {
      const data = await postJSON('/api/decode', { stego_text, password });
      document.getElementById('dec-result').value = data.message;
      document.getElementById('dec-result-block').style.display = 'block';
      setStatus('dec-status', 'ok', 'The hidden message has been revealed successfully.');
    } catch (e) {
      setStatus('dec-status', 'err', e.message);
    }
  });

  document.getElementById('dec-copy').addEventListener('click', async () => {
    const text = document.getElementById('dec-result').value;
    try {
      await navigator.clipboard.writeText(text);
      setStatus('dec-status', 'ok', 'Copied to the clipboard successfully.');
    } catch (e) {
      setStatus('dec-status', 'err', 'Unable to access the clipboard: ' + e.message);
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
    reader.onload = () => { document.getElementById('chk-stego').value = reader.result; clearStatus('chk-status'); };
    reader.readAsText(file);
    e.target.value = '';  // so the next upload is noticed, even of the same file
  });

  // Hidden characters have no width, so Backspace would seem to do nothing.
  // Remove a run of them together with the visible character before it.
  document.getElementById('chk-stego').addEventListener('keydown', (e) => {
    const box = e.target, end = box.selectionStart;
    if (e.key !== 'Backspace' || end !== box.selectionEnd) return;
    const before = box.value.slice(0, end);
    const run = before.match(/[\u200c\u200d\u2060-\u2064]{2,}$/);
    if (!run) return;
    const rest = Array.from(before.slice(0, run.index));
    rest.pop();
    e.preventDefault();
    box.setRangeText('', rest.join('').length, end, 'end');
    clearStatus('chk-status');
  });
  document.getElementById('chk-stego').addEventListener('input', () => clearStatus('chk-status'));

  document.getElementById('chk-submit').addEventListener('click', async () => {
    clearStatus('chk-status');
    const stego_text = document.getElementById('chk-stego').value;
    if (!stego_text) { setStatus('chk-status', 'err', 'Please enter some text or upload a file to check.'); return; }

    try {
      const data = await postJSON('/api/check', { stego_text });
      if (data.has_hidden_data) {
        setStatus('chk-status', 'ok', 'A hidden message was detected in this text.');
      } else {
        setStatus('chk-status', 'info', data.invisible_count
          ? 'No stegtexthider message was detected. However, ' + data.invisible_count + ' invisible character(s) were found.'
          : 'No hidden content was detected.');
      }
    } catch (e) {
      setStatus('chk-status', 'err', e.message);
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
    server_version = "stegtexthider-webui"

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

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        super().end_headers()

    def _host_allowed(self):
        """On localhost, accept only local Host names. This stops another web
        site from reaching the server through a domain that points to 127.0.0.1."""
        if self.server.server_address[0] != '127.0.0.1':
            return True  # the user chose to expose it with --host
        host = self.headers.get('Host', '').rsplit(':', 1)[0].lower()
        return host in ('127.0.0.1', 'localhost')

    def do_GET(self):
        if not self._host_allowed():
            self._send_json(403, {"error": "Forbidden."})
        elif self.path == '/':
            self._send_html()
        else:
            self._send_json(404, {"error": "Not found."})

    def do_POST(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
        except ValueError:
            length = -1
        if length < 0:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "The submitted content is too large."})
            return
        # Read the body before refusing anything, or some systems drop the reply.
        raw = self.rfile.read(length)
        if not self._host_allowed():
            self._send_json(403, {"error": "Forbidden."})
            return
        # Other web sites cannot send this content type without permission.
        content_type = self.headers.get('Content-Type', '').split(';')[0].strip()
        if content_type != 'application/json':
            self._send_json(415, {"error": "Content-Type must be application/json."})
            return
        try:
            body = json.loads(raw or b'{}')
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            self._send_json(400, {"error": "Invalid JSON request body."})
            return

        handler = {
            '/api/encode': self._handle_encode,
            '/api/decode': self._handle_decode,
            '/api/check': self._handle_check,
        }.get(self.path)
        if handler:
            handler(body)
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
        except (TypeError, ValueError) as exc:
            self._send_json(400, {"error": str(exc)})

    def _handle_check(self, body):
        stego_text = body.get('stego_text') or ''
        try:
            found = has_hidden_data(stego_text)
            self._send_json(200, {"has_hidden_data": found,
                                  "invisible_count": len(scan_text(stego_text))})
        except TypeError as exc:
            self._send_json(400, {"error": str(exc)})


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, open_browser: bool = True):
    """Start the local web UI server and block until interrupted (Ctrl+C)."""
    server = ThreadingHTTPServer((host, port), _Handler)
    url = f"http://{host}:{server.server_port}/"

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
