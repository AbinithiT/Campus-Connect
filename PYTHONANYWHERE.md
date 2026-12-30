# Deploying Campus-Connect on PythonAnywhere

This setup serves **both** the Django REST API (`/api/*`, `/admin/*`) and the built React SPA (`frontend/dist`) from a **single PythonAnywhere web app** (same origin, no CORS or cross-site cookie issues).

## 1. Push the latest changes to GitHub
Make sure your repo (including the built `frontend/dist/` or build it locally and upload) is pushed to GitHub.

## 2. Clone the repo in a PythonAnywhere Bash console
```bash
git clone https://github.com/AbinithiT/Campus-Connect.git
cd Campus-Connect/backend
```

## 3. Create a virtualenv and install dependencies
```bash
mkvirtualenv --python=/usr/bin/python3.12 campusconnect-venv
pip install -r requirements.txt
```

## 4. Create `backend/.env`
```bash
cat > .env << 'EOF'
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=False
PYTHONANYWHERE_DOMAIN=YOUR_USERNAME.pythonanywhere.com
USE_SQLITE=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
EOF
```
*(If you have an external PostgreSQL database such as Neon/Supabase, omit `USE_SQLITE=True` and set `DATABASE_URL=postgresql://...` instead.)*

## 5. Run migrations, collectstatic, and seed demo data
```bash
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_demo_data --password "YourStrongPassword123!"
```

## 6. Upload the React build (`frontend/dist`)
Build locally on your machine:
```bash
cd frontend
npm run build
```
Then upload the `frontend/dist` folder to:
`/home/YOUR_USERNAME/Campus-Connect/frontend/dist`

*(Or if Node.js is not installed on PythonAnywhere, zip `frontend/dist`, upload it via the **Files** tab, and unzip it in `/home/YOUR_USERNAME/Campus-Connect/frontend/`.)*

## 7. Configure the Web App on PythonAnywhere
In the **Web** tab → **Add a new web app** → **Manual configuration** → **Python 3.12**:

- **Source code:** `/home/YOUR_USERNAME/Campus-Connect/backend`
- **Virtualenv:** `/home/YOUR_USERNAME/.virtualenvs/campusconnect-venv`
- **Static files:**
  - `/static/` → `/home/YOUR_USERNAME/Campus-Connect/backend/staticfiles`
  - `/media/` → `/home/YOUR_USERNAME/Campus-Connect/backend/media`
  - `/assets/` → `/home/YOUR_USERNAME/Campus-Connect/frontend/dist/assets`
  - `/images/` → `/home/YOUR_USERNAME/Campus-Connect/frontend/dist/images`

Replace the contents of your **WSGI configuration file** with:
```python
import os
import sys

project_path = "/home/YOUR_USERNAME/Campus-Connect/backend"
if project_path not in sys.path:
    sys.path.insert(0, project_path)

os.environ["DJANGO_SETTINGS_MODULE"] = "campusconnect.settings"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

Click **Reload** on the Web tab and open `https://YOUR_USERNAME.pythonanywhere.com/`.
