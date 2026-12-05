# Backend API only (the frontend is hosted on Vercel). Build context is the repo root, for data/.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_DEBUG=false
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY data/ /app/data/
# Pre-build the demo SQLite DB so the server listens within seconds of starting.
RUN python manage.py collectstatic --noinput -v 0 && python manage.py migrate --noinput -v 0 && python manage.py seed_demo
EXPOSE 8000
# [::] accepts IPv6 (Railway's healthcheck) and IPv4. Migrate/seed at boot only for an external DATABASE_URL.
CMD ["sh", "-c", "if [ -n \"$DATABASE_URL\" ]; then python manage.py migrate --noinput && python manage.py seed_demo || exit 1; fi; exec gunicorn config.wsgi --worker-class gthread --threads 4 --timeout 120 --bind [::]:${PORT:-8000}"]
