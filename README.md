# PaniPala (পানি পালা)

Bangla-first PWA for fair turns and bills on shallow irrigation pumps in Bangladesh.
Built on Applink **OTP, SMS and Subscription** APIs (mock mode until credentials arrive).

- Spec (binding): [docs/MASTER_PROMPT.md](docs/MASTER_PROMPT.md)
- Progress: [docs/PROGRESS.md](docs/PROGRESS.md)
- API contract: [docs/api.md](docs/api.md) · Applink: [docs/applink.md](docs/applink.md) · SMS: [docs/sms-commands.md](docs/sms-commands.md)

> Status: Phase 0 (skeletons). Full README (architecture, demo logins, Applink risks, licences) comes in Phase 13.

## Requirements

- Python 3.12+ (developed locally on 3.13; Django 5.2 LTS supports both)
- Node.js 20+ (developed on Node 24) and npm

## Backend (Django API, port 8000)

Windows (PowerShell):

```powershell
cd backend
py -3.13 -m venv .venv          # or py -3.12
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py runserver       # http://localhost:8000/api/health/
pytest -q
```

macOS / Linux:

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py runserver
pytest -q
```

> `migrate` is intentionally not run yet: the custom user model arrives in Phase 1.

## Frontend (React + Vite PWA, port 5173)

```bash
cd frontend
npm install
cp .env.example .env.local      # Windows: copy .env.example .env.local
npm run dev                     # http://localhost:5173
npm run build
npm test -- --run
```

## Secrets

Only `.env.example` files are committed. Never commit `.env`, `.env.local` or `db.sqlite3`,
and never paste real Applink credentials into chats or issues.
