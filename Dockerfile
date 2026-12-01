# syntax=docker/dockerfile:1
FROM alpine/git:2.49.1 AS source
RUN git init /source && git -C /source fetch --depth=1 \
      https://github.com/HermanMartinus/bearblog.git 5e4f448ae2d746bac45ac52cd54048475a1a4831 \
    && git -C /source checkout --detach FETCH_HEAD && rm -rf /source/.git

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY --from=source /source/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 bear \
    && useradd --no-log-init --uid 10001 --gid 10001 bear \
    && install -d -m 0700 -o bear -g bear /data
ENV DJANGO_SETTINGS_MODULE=personal_settings \
    BLOG_HOST=jvillegasd.com EDITOR_HOST=edit.jvillegasd.com \
    BLOG_TITLE=jvillegasd
COPY --from=source /source/ .
COPY <<'NOTICE' /app/MODIFICATIONS.md
This copy of Bear Blog includes a separate single-owner deployment configuration.
The original source and copyright notices are retained. See LICENSE.md.
NOTICE

COPY <<'PYTHON' /app/personal_settings.py
import hmac
import os
from pathlib import Path

BLOG_HOST = os.environ["BLOG_HOST"]
EDITOR_HOST = os.environ["EDITOR_HOST"]
os.environ["MAIN_SITE_HOSTS"] = EDITOR_HOST
os.environ["DEBUG"] = "False"

from conf.settings import *  # noqa: E402,F403

SECRET_KEY = os.environ.get("SECRET") or Path("/data/django-secret").read_text().strip()
os.environ.setdefault("SALT", hmac.digest(SECRET_KEY.encode(), b"bearblog visitor hash", "sha256").hex())
ALLOWED_HOSTS = [BLOG_HOST, EDITOR_HOST, "localhost"]
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in (BLOG_HOST, EDITOR_HOST)]
USE_X_FORWARDED_HOST = False
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
X_FRAME_OPTIONS = "DENY"
DATABASES["default"]["NAME"] = "/data/bearblog.sqlite3"
DATABASES["default"]["OPTIONS"] = {"timeout": 20}
STATIC_URL = "/static/"
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
ADMINS = []
MIDDLEWARE = ["personal_requests.route_personal_blog", *MIDDLEWARE]
PYTHON

COPY <<'PYTHON' /app/personal_requests.py
from django.conf import settings
from django.http import HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect


def route_personal_blog(get_response):
    def middleware(request):
        host = request.get_host().split(":")[0].lower()
        path = request.path
        if path == "/healthz/":
            return HttpResponse("ok\n", content_type="text/plain")
        if path.rstrip("/") in {"/signup", "/accounts/signup", "/payment-webhook"}:
            return HttpResponseNotFound()
        if host != settings.EDITOR_HOST and path.split("/")[1] in {
            "accounts", "dashboard", "admin",
        }:
            return HttpResponseNotFound()
        if host == settings.EDITOR_HOST:
            response = redirect("account") if path == "/" and request.is_secure() else get_response(request)
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
            return response
        return get_response(request)

    return middleware
PYTHON

COPY <<'PYTHON' /app/bootstrap_blog.py
import os
import secrets
import sys
import tempfile
from pathlib import Path

DATA = Path("/data")
secret_path = DATA / "django-secret"

if sys.argv[1:] == ["secret"]:
    if not secret_path.exists():
        with tempfile.NamedTemporaryFile(mode="w", dir=DATA) as secret_file:
            secret_file.write(secrets.token_urlsafe(64))
            secret_file.flush()
            os.fsync(secret_file.fileno())
            try:
                os.link(secret_file.name, secret_path)
            except FileExistsError:
                pass
else:
    import django

    django.setup()

    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from blogs.models import Blog, Stylesheet

    with transaction.atomic():
        stylesheet, _ = Stylesheet.objects.get_or_create(
            identifier="default",
            defaults={"title": "Default", "css": Path("templates/styles/blog/default.css").read_text()},
        )
        user_model = get_user_model()
        owner_login = f"owner@{settings.BLOG_HOST}"
        owner = user_model.objects.filter(username=owner_login).first()
        if owner is None:
            owner = user_model.objects.create_user(username=owner_login, email=owner_login)
        Blog.objects.get_or_create(
            subdomain="personal",
            defaults={
                "user": owner,
                "domain": settings.BLOG_HOST,
                "title": os.environ["BLOG_TITLE"],
                "content": "Welcome to my personal site. New posts will appear on the blog.",
                "custom_styles": stylesheet.css,
                "overwrite_styles": True,
                "analytics_active": False,
            },
        )
PYTHON

COPY --chmod=755 <<'SH' /app/start
#!/bin/sh
set -eu
if ! mountpoint -q /data; then
    echo "Mount persistent storage at /data before starting Bear Blog." >&2
    exit 1
fi
python bootstrap_blog.py secret
python manage.py migrate --noinput
python bootstrap_blog.py
exec gunicorn conf.wsgi --bind 0.0.0.0:8000 --workers 1 --threads 2 --access-logfile -
SH

RUN SECRET=build-only python manage.py collectstatic --noinput --verbosity=0
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s \
    CMD python -c 'from urllib.request import urlopen; urlopen("http://localhost:8000/healthz/", timeout=2).close()'
CMD ["/app/start"]
