# Deploying PaniPala

The public demo has three parts:

| Part | Where | Address |
|---|---|---|
| Database (PostgreSQL) | **Neon**, region Singapore | private connection string |
| Backend (Django API + jobs) | **Azure VM**, Ubuntu 24.04, Malaysia West, static IP `74.156.17.58` | `https://panipala-api.malaysiawest.cloudapp.azure.com` |
| Frontend (PWA) | **Vercel** | `https://<project>.vercel.app` |

> **Why a VM and not a free app host:** Applink only accepts calls from a whitelisted IP. The Azure VM has a
> static public IP that is also its **outbound** IP (`curl https://api.ipify.org` on the server prints it).
> That IP is what you give Applink. The spec suggests a DigitalOcean droplet; the steps are the same on any
> Ubuntu server with a fixed IP (see [Other hosts](#other-hosts)).

**Order of work:**
1. Neon (database).
2. Vercel (frontend). You need its URL for the backend's `.env`.
3. The server: code, `.env`, migrate, seed, services, HTTPS.
4. The smoke test.

Never put secrets (`.env`, database URL, Applink password, SSH keys) in git, chat or screenshots.

---

## 1. Neon: the database (5 min)

1. Sign up at https://neon.tech. "Continue with GitHub" works.
2. **Create project**:
   - Name `panipala`.
   - Postgres version: the default.
   - Region **AWS Asia Pacific (Singapore)**.
3. **Dashboard → Connect**:
   - Database `neondb`, role `neondb_owner`.
   - Turn **Connection pooling ON**. The host name then contains `-pooler`.
   - Copy the connection string. It looks like
     `postgresql://neondb_owner:****@ep-xxxx-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require`
4. Keep it for the server's `.env` (`DATABASE_URL`). Don't paste it anywhere else.

The settings already handle Neon's pooled endpoint:
- They require TLS.
- They keep connections for 60 s.
- They disable server-side cursors, which PgBouncer's transaction mode doesn't support.

---

## 2. Vercel: the frontend (5 min)

1. Sign up at https://vercel.com with GitHub. Allow it to read the `PaniPala` repository.
2. **Add New → Project → Import** `PaniPala`, then fill in:

   | Setting | Value |
   |---|---|
   | Root Directory | `frontend` |
   | Framework Preset | Vite (detected; `frontend/vercel.json` sets the build too) |
   | Build Command | `npm run build` |
   | Output Directory | `dist` |
   | Environment Variables | `VITE_API_BASE_URL` = `https://panipala-api.malaysiawest.cloudapp.azure.com`<br>`VITE_POLL_MS` = `5000`<br>`VITE_DEV_TOOLS` = `1` (keeps the `/dev/sms` page for the mock-mode demo) |

3. **Deploy.** Note the production URL, for example `https://pani-pala.vercel.app`. That's your `FRONTEND_URL`.

What `frontend/vercel.json` does:
- Sends every app route (`/o/today`, `/f/bills/12` …) to `index.html`, so reloading a page works.
- Stops `sw.js` and the manifest from being cached, so PWA updates arrive.

Every push to `main` redeploys automatically. If you change a `VITE_*` variable, redeploy: Deployments →
⋯ → **Redeploy**.

---

## 3. The server (Azure VM)

### 3.1 Already done

- **The VM:** Ubuntu 24.04 in Malaysia West, user `panipala`.
- **The address:** a static Standard public IP `74.156.17.58` with DNS name
  `panipala-api.malaysiawest.cloudapp.azure.com`.
- **Networking:** the Azure network security group allows ports 22, 80 and 443, and ufw allows OpenSSH and
  Nginx Full.
- **Software:** Python 3.12, nginx, git, certbot, build tools, and 2 GB of swap.

Log in from Windows:

```powershell
ssh -i "$HOME\.ssh\panipala_ed25519" panipala@74.156.17.58
```

<details><summary>How the VM was created (for a rebuild)</summary>

1. Portal → Virtual machines → Create:
   - Region: one allowed by the student policy. Malaysia West, Indonesia Central, Japan East, Korea Central or
     UAE North.
   - Image: Ubuntu Server 24.04 LTS x64.
   - Size: B-series with at least 1 GB RAM.
   - Authentication: SSH key, user `panipala`.
   - Inbound ports: 22, 80, 443.
2. Disks: Standard SSD (LRS).
3. Networking:
   - Public IP: Standard, **Static**, zone-redundant or no zone.
   - **Untick "Delete public IP and NIC when VM is deleted".**
   - Load balancing: none.
4. Management: auto-shutdown off.
5. After the VM is created: Public IP → Configuration → DNS name label `panipala-api`.
6. Base packages, on the server:
   ```bash
   sudo apt update && sudo apt -y upgrade
   sudo apt install -y python3-venv python3-pip python3-dev build-essential nginx git certbot python3-certbot-nginx
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw --force enable
   ```
</details>

### 3.2 Get the code

The commands differ for a public and a private repository.

**Public repository:**
```bash
cd ~
git clone https://github.com/MrThalamus/PaniPala.git
```

**Private repository: use a read-only deploy key**
1. On the server, make the key and print its public half:
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/github_deploy -N "" -C "panipala-server"
   cat ~/.ssh/github_deploy.pub
   ```
2. On GitHub, open the repo → Settings → Deploy keys → Add deploy key:
   - Paste the `.pub` line.
   - Leave **"Allow write access" unticked**.
3. Back on the server, clone:
   ```bash
   printf 'Host github.com\n  IdentityFile ~/.ssh/github_deploy\n  IdentitiesOnly yes\n' >> ~/.ssh/config
   ssh -o StrictHostKeyChecking=accept-new -T git@github.com   # "successfully authenticated" is fine
   cd ~ && git clone git@github.com:MrThalamus/PaniPala.git
   ```

### 3.3 Python environment

```bash
cd ~/PaniPala/backend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

### 3.4 The production `.env`

Generate the two secrets on the server:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # DJANGO_SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # APPLINK_WEBHOOK_SECRET
```

Create the file:

```bash
cd ~/PaniPala/backend
cp .env.example .env
nano .env        # edit, then Ctrl+O Enter to save, Ctrl+X to exit
chmod 600 .env
```

Set these values. Keep every other line from `.env.example` as it is:

```ini
DJANGO_SECRET_KEY=<the 50-char secret>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=panipala-api.malaysiawest.cloudapp.azure.com,localhost,127.0.0.1
DATABASE_URL=<the Neon pooled connection string>
CORS_ALLOWED_ORIGINS=https://<your-project>.vercel.app
CSRF_TRUSTED_ORIGINS=https://<your-project>.vercel.app,https://panipala-api.malaysiawest.cloudapp.azure.com
FRONTEND_URL=https://<your-project>.vercel.app

APPLINK_MODE=mock
APPLINK_WEBHOOK_SECRET=<the 32-char secret>
DEV_TOOLS_ENABLED=1
DEMO_ADMIN_PASSWORD=<a strong password you choose>
```

- **Mock mode for now.** `APPLINK_MODE=mock` and `DEV_TOOLS_ENABLED=1` are for the hosted demo: the OTP is
  always `123456`, and `/dev/sms` shows every SMS. **Anyone with the link can log in to any demo account.**
  That's acceptable for a demo with seeded data only. Phase 15 switches to live mode and turns dev tools off.
- **The server refuses to start** with `DJANGO_DEBUG=0` and the default `change-me` secret key, on purpose.

### 3.5 Database, static files and demo data

```bash
cd ~/PaniPala/backend
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py check --deploy
.venv/bin/python manage.py seed_demo          # add --reset to rebuild later
```

- **`check --deploy`:** two warnings are expected, `security.W005` and `security.W021`. HSTS
  deliberately doesn't cover subdomains or the preload list, because `cloudapp.azure.com` is a shared domain.
- **`seed_demo`** prints the demo logins. Run it again on the morning of the demo (with `--reset`), so
  today's turns fit the clock (see `docs/demo-script.md`).

### 3.6 Services: Gunicorn and the jobs loop

```bash
sudo cp ~/PaniPala/deploy/systemd/panipala.service /etc/systemd/system/
sudo cp ~/PaniPala/deploy/systemd/panipala-jobs.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now panipala panipala-jobs
systemctl status panipala panipala-jobs --no-pager
curl -s http://127.0.0.1:8000/api/health/; echo     # {"status": "ok", ...}
```

- **`panipala`:** Gunicorn on `127.0.0.1:8000`. It's reachable only through Nginx; ports 8000 are closed
  anyway.
- **`panipala-jobs`:** `python manage.py run_jobs --loop 60`.
- Both restart automatically and start on boot.

### 3.7 Nginx and HTTPS

```bash
sudo cp ~/PaniPala/deploy/nginx/panipala.conf /etc/nginx/sites-available/panipala
sudo ln -sf /etc/nginx/sites-available/panipala /etc/nginx/sites-enabled/panipala
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d panipala-api.malaysiawest.cloudapp.azure.com --redirect -m <your-email> --agree-tos -n
curl -s https://panipala-api.malaysiawest.cloudapp.azure.com/api/health/; echo
```

- **Certificate:** certbot adds the HTTPS server block to the Nginx file, plus the HTTP → HTTPS redirect.
  It also renews the certificate automatically (`systemctl list-timers | grep certbot`).
- **`X-Forwarded-For`:** the Nginx file **overwrites** this header with the real client IP instead of
  appending to it. The app trusts its first value for webhook IP allow-listing and OTP rate limits, so a
  client can't fake it.

### 3.8 Updating after a new commit

Push from your PC, then on the server:

```bash
cd ~/PaniPala && git pull
cd backend
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
sudo systemctl restart panipala panipala-jobs
```

Vercel redeploys the frontend by itself.

### 3.9 Logs

```bash
journalctl -u panipala -n 100 --no-pager        # API (requests, errors)
journalctl -u panipala-jobs -n 50 --no-pager    # jobs loop
sudo tail -n 50 /var/log/nginx/error.log
```

---

## 4. Applink callback URLs (Phase 15, live mode)

Register these in the Applink portal. `<secret>` is `APPLINK_WEBHOOK_SECRET` from `.env`.

```
https://panipala-api.malaysiawest.cloudapp.azure.com/api/applink/sms/receive/?token=<secret>
https://panipala-api.malaysiawest.cloudapp.azure.com/api/applink/sms/report/?token=<secret>
https://panipala-api.malaysiawest.cloudapp.azure.com/api/applink/subscription/notify/?token=<secret>
```

The **server IP to whitelist** with Applink is `74.156.17.58`. Confirm it on the server before you send it:
`curl -s https://api.ipify.org`.

---

## 5. Smoke test (after every deploy)

| # | Check | Expected |
|---|---|---|
| 1 | `https://panipala-api.malaysiawest.cloudapp.azure.com/api/health/` | `{"status": "ok", ...}` over HTTPS with a valid lock icon |
| 2 | `http://…/api/health/` (plain HTTP) | Redirects to HTTPS |
| 3 | Open the Vercel URL on a phone | Bangla login page. Chrome offers "Install app" / "Add to Home screen". |
| 4 | Log in as owner `01912000001`, code `123456` | Owner home with counters; no CORS errors in DevTools → Console |
| 5 | In a private window, log in as farmer `01912000002` → **বুকিং** → book a free slot | Booking is "requested" |
| 6 | Owner → **অনুরোধ** → confirm. Then **আজ** → start → pause (বিদ্যুৎ নেই) → resume → stop | The farmer's home shows the live timer; a bill is created |
| 7 | `<vercel-url>/dev/sms` | OTP, confirmation and bill SMS are listed (mock) |
| 8 | Farmer → **বিল** → accept. Owner → **বাকি** | The dues board updates |
| 9 | `https://panipala-api…/admin/`, admin `01900000000` / `DEMO_ADMIN_PASSWORD` | Django admin loads with styles (static files OK) |
| 10 | `systemctl status panipala-jobs` | `active (running)` |

---

## 6. Troubleshooting

| Symptom | Fix |
|---|---|
| `502 Bad Gateway` | Gunicorn isn't running: `journalctl -u panipala -n 50`. Usually a `.env` problem, for example a missing secret key or a wrong `DATABASE_URL`. |
| `400 Bad Request` from the API | The host name is missing from `DJANGO_ALLOWED_HOSTS` |
| Browser console: "blocked by CORS policy" | `CORS_ALLOWED_ORIGINS` must be exactly the Vercel URL: `https://`, no trailing slash. Restart `panipala` after the change. |
| Admin login: "CSRF verification failed" | Add `https://panipala-api.malaysiawest.cloudapp.azure.com` to `CSRF_TRUSTED_ORIGINS` |
| certbot: "Timeout during connect" | Ports 80/443 must be open in the Azure network security group **and** in ufw |
| Frontend still calls `localhost:8000` | Set `VITE_API_BASE_URL` in Vercel, then **Redeploy** (Vite bakes variables in at build time) |
| Database errors about SSL or channel binding | Use the **pooled** Neon string with `sslmode=require`. `pip install -r requirements.txt` installs psycopg with its own up-to-date libpq. |
| The server got slow or was killed | `free -h`: swap must be 2 GB. `journalctl -k | grep -i oom` shows out-of-memory kills. |

---

## Other hosts

The backend runs anywhere that can run the Docker image, or Python 3.12 with Gunicorn. **For Applink, the
host must have a fixed outbound IP.**

```bash
docker build -t panipala-api backend
docker run --env-file backend/.env -p 8000:8000 panipala-api                                   # API
docker run --env-file backend/.env panipala-api python manage.py run_jobs --loop 60            # jobs
docker run --env-file backend/.env panipala-api python manage.py migrate                       # once per release
```

- **The image:** `python:3.12-slim`. It runs as a non-root user, has static files collected at build time
  and starts with `CMD gunicorn -c gunicorn.conf.py config.wsgi`.
- **Platforms that use a Procfile:** use `backend/Procfile` (`web` = Gunicorn, `worker` = jobs loop).
- **DigitalOcean (the spec's original choice):**
  1. Create a 1 GB Ubuntu 24.04 droplet in Singapore.
  2. Follow sections 3.2–3.7 unchanged; only the user, host name and IP differ.
  3. Edit `server_name` in `deploy/nginx/panipala.conf` and the paths in `deploy/systemd/*.service`.
  4. A droplet's own public IPv4 is its outbound IP. A Reserved IP is inbound-only by default.
