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
