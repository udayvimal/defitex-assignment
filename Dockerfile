# Stage 1: build the React app.
FROM node:22-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Django serves the API and the built app on one port.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_DEBUG=false
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY data/ /app/data/
COPY --from=frontend /app/frontend/dist /app/frontend/dist
# Pre-build the demo SQLite DB so the container listens within seconds of starting.
RUN python manage.py collectstatic --noinput -v 0 && python manage.py migrate --noinput -v 0 && python manage.py seed_demo
EXPOSE 8000
# With the baked SQLite DB, start serving at once; migrate/seed at start only for an external DATABASE_URL.
CMD ["sh", "-c", "if [ -n \"$DATABASE_URL\" ]; then python manage.py migrate --noinput && python manage.py seed_demo || exit 1; fi; exec gunicorn config.wsgi --worker-class gthread --threads 4 --timeout 120 --bind [::]:${PORT:-8000}"]
