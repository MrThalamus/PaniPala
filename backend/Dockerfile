# PaniPala API. Build: docker build -t panipala-api backend
# Run:   docker run --env-file backend/.env -p 8000:8000 panipala-api
# Jobs:  docker run --env-file backend/.env panipala-api python manage.py run_jobs --loop 60
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Static files are built into the image (served by WhiteNoise). The key below exists only for this step.
RUN DJANGO_DEBUG=0 DJANGO_SECRET_KEY=collectstatic-build-only python manage.py collectstatic --noinput

RUN useradd --create-home --uid 10001 panipala && chown -R panipala /app
USER panipala

EXPOSE 8000
CMD ["gunicorn", "-c", "gunicorn.conf.py", "config.wsgi"]
