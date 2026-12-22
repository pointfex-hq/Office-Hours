FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/portal
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY office_hours ./office_hours
COPY messaging ./messaging
COPY manage.py ./
USER 10001:10001
CMD ["sh","-ec","exec gunicorn --bind 0.0.0.0:${PORT:?Missing PORT} office_hours.wsgi:application"]
