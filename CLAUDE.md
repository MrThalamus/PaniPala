# PaniPala — rules for Claude Code

Spec: docs/MASTER_PROMPT.md (binding). Product: docs/PaniPala-proposal.md. Progress: docs/PROGRESS.md.

## Workflow
- Do only the phase Alice asks for. Stop and report (MASTER_PROMPT section 11). Never start the next phase.
- Touch only files allowed by the phase; ask before touching others.
- Do not invent names. Models, fields, statuses, endpoints and env vars come from MASTER_PROMPT sections 3–9.
- Applink: only fields from MASTER_PROMPT section 8 / docs/applink.md. Unknowns stay `# TODO(applink): ...`.
- Pin versions from what pip/npm actually installed. Never write versions from memory.
- End of phase: tests + build pass, update docs/PROGRESS.md, `git commit -m "phase N: ..."`.

## Backend
- Run: `cd backend && source .venv/bin/activate && python manage.py runserver`; tests: `pytest -q`; jobs: `python manage.py run_jobs`.
- Writes only via services.py inside transaction.atomic(); views stay thin. Booking status changes only via bookings/state.py.
- billing/engine.py is pure (no Django, no now()). Same test vectors as frontend: shared/billing_cases.json.
- Money = integer taka. Time = Asia/Dhaka, aware datetimes. Phone = core.phone.normalize_phone → 8801XXXXXXXXX.
- Every state change writes core.AuditLog. Errors: core.exceptions.DomainError(code, message, status).
- Objects outside a user's scope return 404.
- No secrets in git. Only .env.example files are committed.

## Frontend
- Run: `cd frontend && npm run dev`; build: `npm run build`; tests: `npm test -- --run`.
- React + Vite + TS + Tailwind v4 (@tailwindcss/vite, no tailwind.config.js). TanStack Query, react-i18next, vite-plugin-pwa, dexie.
- No hard-coded user-visible strings: add keys to both src/i18n/bn.json and en.json.
- api/types.ts mirrors the API contract. Polling 5 s only on live/day/dashboard queries.
- Mobile first: bottom nav < md, sidebar ≥ md, no horizontal overflow at 360 px, touch targets ≥ 44 px.
