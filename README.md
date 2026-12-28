# HealthConnect

Platform foundation: facilities (tenants), roles, JWT login, audit log.

## Run (Python 3.11+)
    cd backend
    python -m venv .venv
    source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    export DEBUG=1                   # Windows PowerShell: $env:DEBUG="1"
    python manage.py migrate
    python manage.py test core
    python manage.py runserver

API docs: http://127.0.0.1:8000/api/docs/

SQLite is used unless POSTGRES_DB, POSTGRES_USER and POSTGRES_PASSWORD are set.

## Frontend (React + Vite)
Requires Node.js 20 or newer (nodejs.org, LTS version).

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173. The Django server must also be running on port 8000;
the dev server forwards /api requests to it.

## Running the full system (development)

Backend (from `backend/`, with `DEBUG=1` and the POSTGRES_* variables set):

    python manage.py makemigrations
    python manage.py migrate
    python manage.py seed_demo          # demo sites and accounts (never on production)
    python manage.py runserver

Frontend (from `frontend/`):

    npm install
    npm run dev                         # http://localhost:5173, proxies /api to Django

All endpoints are versioned under `/api/v1/`. Swagger: `/api/docs/`.
Demo accounts: `<code>_<role>` (codes dgh, ych, dcp, yhp; roles such as clinician, lab_personnel,
inventory_officer, safety_officer, surveillance_officer, facility_manager, admin, auditor) and
`authority_*` for the regulator. Password for all: `Demo-Pass-2026!`.
