FROM node:24-alpine AS frontend-build
WORKDIR /srv/portal/office-hours
COPY office-hours/package.json office-hours/package-lock.json ./
RUN npm ci
COPY office-hours/ ./
RUN npm run build

FROM python:3.12-slim AS build
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/portal
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/portal
COPY --from=build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=build /usr/local/bin /usr/local/bin
COPY manage.py ./
COPY office_hours ./office_hours
COPY messaging ./messaging
COPY accounts ./accounts
COPY packages ./packages
COPY ai ./ai
COPY scripts ./scripts
COPY --from=frontend-build /srv/portal/office_hours/static/build ./office_hours/static/build
COPY docker-entrypoint.sh ./
RUN DJANGO_SECRET_KEY=build-only-not-a-secret ALLOWED_HOSTS=build.invalid \
    DATABASE_URL=postgresql://build:build@127.0.0.1:5432/build \
    python manage.py collectstatic --noinput \
    && mkdir -p /srv/data \
    && chown -R 10001:10001 /srv/data
USER 10001:10001
EXPOSE 8000
CMD ["sh", "docker-entrypoint.sh"]
