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
