import project.admin  # noqa: F401 — `project` is not an installed app, so admin is not autodiscovered

from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from core import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", RedirectView.as_view(url="/admin/"), name="home-redirect-admin"),
    path("gowa/", views.gowa_webhook, name="gowa-webhook"),
]
