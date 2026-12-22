# TradePort: export-import portal (Flask)

Features: login/register, products with HS codes, export/import shipments, status tracking, dashboard totals. Demo data is seeded on first run.

## Run locally
    pip install -r requirements.txt
    python app.py        # http://127.0.0.1:5000
Demo login: demo@tradeport.test / demo1234

## Deploy (Render, free tier)
1. Push this folder to a GitHub repo.
2. On render.com choose New > Blueprint and select the repo. render.yaml creates the web service and a PostgreSQL database and sets SECRET_KEY and DATABASE_URL.
3. Open the URL Render gives you and log in with the demo account.
Before real use: delete the demo user, and note that free Render databases expire.
