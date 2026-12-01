# syntax=docker/dockerfile:1
FROM alpine/git:2.49.1 AS source
RUN git init /source && git -C /source fetch --depth=1 \
      https://github.com/HermanMartinus/bearblog.git 5e4f448ae2d746bac45ac52cd54048475a1a4831 \
    && git -C /source checkout --detach FETCH_HEAD && rm -rf /source/.git \
    && grep -qx 'Django==6\.0\.8' /source/requirements.txt \
    && sed -i 's/^Django==6\.0\.8$/Django==6.0.10/' /source/requirements.txt

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY --from=source /source/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 bear \
    && useradd --no-log-init --uid 10001 --gid 10001 bear \
    && install -d -m 0700 -o bear -g bear /data
ENV DJANGO_SETTINGS_MODULE=personal_settings \
    BLOG_TITLE="My blog"
COPY --from=source /source/ .
COPY <<'NOTICE' /app/MODIFICATIONS.md
This copy of Bear Blog includes a separate single-owner deployment configuration.
The original source and copyright notices are retained. See LICENSE.md.
NOTICE

COPY --chmod=644 app/*.py /app/

COPY --chmod=755 <<'SH' /app/start
#!/bin/sh
set -eu
: "${BLOG_HOST:?Set BLOG_HOST to the public hostname}"
: "${EDITOR_HOST:?Set EDITOR_HOST to the editor hostname}"
if ! mountpoint -q /data; then
    echo "Mount persistent storage at /data before starting Bear Blog." >&2
    exit 1
fi
python bootstrap_blog.py secret
python manage.py migrate --noinput
python bootstrap_blog.py
exec gunicorn conf.wsgi --bind 0.0.0.0:8000 --workers 1 --threads 2 --access-logfile -
SH

RUN SECRET=build-only BLOG_HOST=blog.invalid EDITOR_HOST=edit.invalid \
    python manage.py collectstatic --noinput --verbosity=0
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s \
    CMD python -c 'from urllib.request import urlopen; urlopen("http://localhost:8000/healthz/", timeout=2).close()'
CMD ["/app/start"]
