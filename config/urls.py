from django.contrib import admin
from django.urls import path, include
from django.shortcuts import render
from django.conf import settings
from django.conf.urls.static import static
from django.middleware.csrf import get_token


def home(request):
    satyachain_config = {
        "isAuthenticated": request.user.is_authenticated,
        "username": request.user.get_username() if request.user.is_authenticated else "",
        "csrfToken": get_token(request),
    }
    return render(
        request,
        "react_home.html",
        {"satyachain_config": satyachain_config},
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", home, name="home"),
    path("accounts/", include("accounts.urls")),
]


# Serve uploaded media files during development.
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
