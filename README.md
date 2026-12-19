# TripLedger

Travel expense tracking and budget dashboard. Google Sheets is the data entry point, and the dashboard updates automatically.

## Structure

    tripledger/
    ├── app.py                       <- Vercel FastAPI entry point
    ├── backend/
    │   ├── .env.example             <- local environment variable template
    │   ├── requirements.txt
    │   ├── app/                     <- FastAPI, Google Sheets, analytics and sync
    │   └── static/index.html        <- dashboard and PDF report previews
    ├── requirements.txt             <- Vercel dependency entry point
    └── vercel.json

The dashboard is a single HTML file in plain JavaScript; there is no separate frontend build.

## Run locally

    cd backend
    python -m venv .venv
    source .venv/bin/activate        (Windows: .venv\Scripts\activate)
    pip install -r requirements.txt
    # Windows PowerShell:
    Copy-Item .env.example .env
    # Set SPREADSHEET_ID in backend/.env to the spreadsheet ID, not its URL.
    # Keep service-account.json in this backend folder.
    uvicorn app.main:app --reload --port 8000

Open http://localhost:8000

## Deploy to Vercel

1. Push this project folder to a private GitHub repository. The root `.gitignore` excludes local `.env` files, virtual environments, and service-account JSON files.
2. In Vercel, choose **Add New → Project**, import the repository, and leave the project root at the repository root.
3. In **Project Settings → Environment Variables**, add these server-side variables for Production (and Preview if needed):
   - `SPREADSHEET_ID`: the spreadsheet ID only, not the full URL.
   - `GOOGLE_SERVICE_ACCOUNT_JSON`: the complete contents of the service-account JSON key file. Paste it only into Vercel's protected environment-variable form; never put it in Git, source code, a `NEXT_PUBLIC_` variable, or a chat message.
4. Share the Google Sheet with the service account's `client_email` as a **Viewer**. The app uses read-only Sheets access. Ensure the Google Sheets API is enabled for the service account's Google Cloud project.
5. Redeploy after setting or changing environment variables. Vercel's Git integration can deploy subsequent pushes automatically.

The Vercel function reads the sheet when `/api/data` is requested; it does not depend on a continuously running background poller. Local development still uses the background sync loop. Never upload `.env` or any service-account key to GitHub.

## API

- GET  /api/data          dashboard data, sync status, validation errors
- POST /api/refresh       sync now
- GET  /api/trips/{id}    one trip with its expenses
- GET  /api/health        server check

## Credentials and privacy

- Never commit `.env`, `service-account.json`, or any other service-account key.
- The spreadsheet ID and service-account JSON belong in local environment configuration or Vercel server-side environment variables only.
- Anyone who can access the deployed dashboard can see the data it displays; share the Vercel deployment only with intended viewers or add authentication before making it public.
