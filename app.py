"""
CodeAlpha Backend Internship - Task 1: Simple URL Shortener
Stack: Flask (Python) + SQLite

Endpoints:
    GET  /                    -> simple frontend
    POST /api/shorten         -> create short URL  (JSON: {"url": "...", "custom_code": "optional"})
    GET  /<code>              -> redirect to original URL
    GET  /api/stats/<code>    -> info + click count for a short code
    GET  /api/urls            -> list recent short URLs
"""
import os
import random
import re
import sqlite3
import string
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import (Flask, g, jsonify, redirect, render_template_string,
                   request)

app = Flask(__name__)
DATABASE = os.environ.get("DATABASE", "urls.db")
CODE_LENGTH = 6
ALPHABET = string.ascii_letters + string.digits
CUSTOM_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
RESERVED = {"api", "static", "favicon.ico"}


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DATABASE) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS urls (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                short_code   TEXT NOT NULL UNIQUE,
                original_url TEXT NOT NULL,
                created_at   TEXT NOT NULL,
                clicks       INTEGER NOT NULL DEFAULT 0
            )
            """
        )


# ----------------------------------------------------------------- helpers
def is_valid_url(url):
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def code_exists(db, code):
    row = db.execute("SELECT 1 FROM urls WHERE short_code = ?", (code,)).fetchone()
    return row is not None


def generate_code(db):
    for _ in range(20):
        code = "".join(random.choices(ALPHABET, k=CODE_LENGTH))
        if not code_exists(db, code):
            return code
    # extremely unlikely; fall back to a longer code
    return "".join(random.choices(ALPHABET, k=CODE_LENGTH + 4))


def row_to_dict(row):
    return {
        "short_code": row["short_code"],
        "short_url": request.host_url + row["short_code"],
        "original_url": row["original_url"],
        "created_at": row["created_at"],
        "clicks": row["clicks"],
    }


# ------------------------------------------------------------------ routes
@app.route("/")
def index():
    return render_template_string(PAGE)


@app.route("/api/shorten", methods=["POST"])
def shorten():
    data = request.get_json(silent=True) or request.form
    url = (data.get("url") or "").strip()
    custom = (data.get("custom_code") or "").strip()

    if not url:
        return jsonify(error="'url' is required"), 400
    if not is_valid_url(url):
        return jsonify(error="Invalid URL. It must start with http:// or https://"), 400

    db = get_db()

    # Same URL already shortened (and no custom code asked) -> reuse
    if not custom:
        existing = db.execute(
            "SELECT * FROM urls WHERE original_url = ? ORDER BY id LIMIT 1", (url,)
        ).fetchone()
        if existing:
            return jsonify(row_to_dict(existing)), 200

    if custom:
        if not CUSTOM_CODE_RE.match(custom):
            return jsonify(error="Custom code must be 3-32 chars: letters, numbers, - or _"), 400
        if custom.lower() in RESERVED:
            return jsonify(error="This custom code is reserved"), 400
        if code_exists(db, custom):
            return jsonify(error="This custom code is already taken"), 409
        code = custom
    else:
        code = generate_code(db)

    db.execute(
        "INSERT INTO urls (short_code, original_url, created_at) VALUES (?, ?, ?)",
        (code, url, datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )
    db.commit()
    row = db.execute("SELECT * FROM urls WHERE short_code = ?", (code,)).fetchone()
    return jsonify(row_to_dict(row)), 201


@app.route("/api/stats/<code>")
def stats(code):
    row = get_db().execute("SELECT * FROM urls WHERE short_code = ?", (code,)).fetchone()
    if row is None:
        return jsonify(error="Short code not found"), 404
    return jsonify(row_to_dict(row))


@app.route("/api/urls")
def list_urls():
    rows = get_db().execute("SELECT * FROM urls ORDER BY id DESC LIMIT 20").fetchall()
    return jsonify([row_to_dict(r) for r in rows])


@app.route("/<code>")
def follow(code):
    db = get_db()
    row = db.execute("SELECT * FROM urls WHERE short_code = ?", (code,)).fetchone()
    if row is None:
        return jsonify(error="Short URL not found"), 404
    db.execute("UPDATE urls SET clicks = clicks + 1 WHERE id = ?", (row["id"],))
    db.commit()
    return redirect(row["original_url"], code=302)


# ---------------------------------------------------------------- frontend
PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>URL Shortener</title>
<style>
  *{box-sizing:border-box}
  body{font-family:system-ui,Segoe UI,Arial,sans-serif;background:#f3f4f8;margin:0;color:#1f2937}
  .wrap{max-width:640px;margin:48px auto;padding:0 16px}
  .card{background:#fff;border-radius:14px;padding:28px;box-shadow:0 4px 18px rgba(0,0,0,.07)}
  h1{margin:0 0 4px;font-size:26px}
  p.sub{margin:0 0 20px;color:#6b7280}
  input{width:100%;padding:12px 14px;border:1px solid #d1d5db;border-radius:10px;font-size:15px;margin-bottom:10px}
  button{background:#4f46e5;color:#fff;border:0;border-radius:10px;padding:12px 18px;font-size:15px;cursor:pointer;width:100%}
  button:hover{background:#4338ca}
  #result{margin-top:18px;display:none;padding:14px;background:#eef2ff;border-radius:10px;word-break:break-all}
  #result.err{background:#fee2e2;color:#991b1b}
  #result a{color:#4338ca;font-weight:600}
  table{width:100%;border-collapse:collapse;margin-top:24px;font-size:13px}
  th,td{text-align:left;padding:8px;border-bottom:1px solid #e5e7eb;word-break:break-all}
  .copy{background:#111827;width:auto;padding:6px 10px;font-size:12px;margin-top:8px}
</style>
</head>
<body>
<div class="wrap"><div class="card">
  <h1>URL Shortener</h1>
  <p class="sub">Paste a long URL and get a short link.</p>
  <input id="url" placeholder="https://example.com/very/long/link" autocomplete="off">
  <input id="custom" placeholder="Custom code (optional)" autocomplete="off">
  <button onclick="shorten()">Shorten</button>
  <div id="result"></div>
  <table id="list" style="display:none">
    <thead><tr><th>Short</th><th>Original</th><th>Clicks</th></tr></thead>
    <tbody></tbody>
  </table>
</div></div>
<script>
const $ = id => document.getElementById(id);
function esc(s){return s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function shorten(){
  const res = $('result');
  const r = await fetch('/api/shorten',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({url:$('url').value,custom_code:$('custom').value})});
  const d = await r.json();
  res.style.display='block';
  if(!r.ok){res.className='err';res.textContent=d.error;return;}
  res.className='';
  res.innerHTML='Short URL: <a href="'+esc(d.short_url)+'" target="_blank">'+esc(d.short_url)+'</a><br>'+
    '<button class="copy" onclick="navigator.clipboard.writeText(\\''+esc(d.short_url)+'\\')">Copy</button>';
  load();
}
async function load(){
  const d = await (await fetch('/api/urls')).json();
  const tb = document.querySelector('#list tbody');
  tb.innerHTML = d.map(u=>'<tr><td><a href="'+esc(u.short_url)+'" target="_blank">'+esc(u.short_code)+
    '</a></td><td>'+esc(u.original_url)+'</td><td>'+u.clicks+'</td></tr>').join('');
  $('list').style.display = d.length ? 'table' : 'none';
}
load();
</script>
</body>
</html>
"""

init_db()

if __name__ == "__main__":
    app.run(debug=True)
