# CodeAlpha_URLShortener

Task 1 of the CodeAlpha Backend Development Internship: a simple URL shortener built with **Flask** and **SQLite**.

## Features
- `POST /api/shorten` creates a unique short code for a long URL
- Optional custom short code
- Same long URL returns the existing short code
- `GET /<code>` redirects to the original URL (and counts clicks)
- `GET /api/stats/<code>` shows details and click count
- `GET /api/urls` lists the 20 most recent links
- Simple frontend at `/`

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## API examples
```bash
curl -X POST http://127.0.0.1:5000/api/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.codealpha.tech"}'

curl -i http://127.0.0.1:5000/<code>
curl http://127.0.0.1:5000/api/stats/<code>
```

## Tech
Python, Flask, SQLite (`urls.db` is created automatically).
