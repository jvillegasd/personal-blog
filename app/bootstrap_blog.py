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
