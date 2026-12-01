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
