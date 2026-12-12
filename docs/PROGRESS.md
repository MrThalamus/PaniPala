# PaniPala — Progress

## Phase 0 — Repo setup, CLAUDE.md, skeletons (12 Dec 2026)

**Done**
- Git repo, `.gitignore`, `CLAUDE.md` (MASTER_PROMPT section 13 verbatim), README with run instructions.
- `docs/MASTER_PROMPT.md`, `docs/api.md` (section 7), `docs/applink.md` (section 8 + empty Findings), `docs/sms-commands.md` (section 9).
- `shared/billing_cases.json`: the six cases of 6.1, date 2027-02-06, `+06:00` offsets, with run/paused seconds.
- Backend: Django 5.2 project `config`, env-driven settings (all keys of 3.3), Asia/Dhaka, DRF + simplejwt defaults, CORS, WhiteNoise, `apps.core` with `GET /api/health/`. `requirements.txt` pinned from `pip freeze`. pytest + 1 health test.
- Frontend: Vite React-TS, Tailwind v4 via `@tailwindcss/vite` (no config file), React Router, TanStack Query, i18next (`bn` default, `en`), self-hosted Noto Sans Bengali, AppShell (bottom nav < md, sidebar ≥ md, top bar with language toggle), Home page calling `/api/health/`. Vitest with an i18n key-parity test.

**Assumptions / deviations**
- Python 3.12 is not installed on this machine; the venv uses **Python 3.13** (Django 5.2 supports it). The Dockerfile in Phase 14 will still use 3.12.
- Health test lives in `backend/apps/core/tests/` (the Phase 0 file list did not name a tests location).
- `config/settings.py` lists `rest_framework`, `corsheaders`, `apps.core`. `migrate` is not run (Phase 1).
- Frontend extra files: `src/pages/Home.tsx` (temporary health home, replaced by role homes in Phase 3), `src/components/layout/navItems.tsx` (shared nav list), `src/vite-env.d.ts`, `src/api/client.ts` + `types.ts` (minimal), `src/test/i18n.test.ts` (key parity, so `npm test` has a test).
- `tsconfig.app.json`: added `resolveJsonModule` (JSON imports for i18n and later `billing_cases.json`).
- Language preference stored in `localStorage` key `panipala.lang`; `<html lang>` follows it (Bangla base font 17 px).
- `pytest.ini` ignores WhiteNoise's "No directory at staticfiles" warning (folder appears after `collectstatic` in Phase 14).

**Known gaps**
- Placeholder nav links (`/book`, `/bills`, …) go to Not Found until their phases.
- `docs/PaniPala-proposal.md` not in the repo yet: Alice to add it.
- `npm install` reports 4 moderate audit advisories in dev/build dependencies; not addressed.

**How to verify**
- `cd backend && .venv\Scripts\activate && pytest -q` → 1 passed; `python manage.py runserver` → http://localhost:8000/api/health/.
- `cd frontend && npm run build && npm test -- --run`; `npm run dev` → http://localhost:5173 (Bangla shell, toggle in the top bar; resize to 375 px / 1280 px).
