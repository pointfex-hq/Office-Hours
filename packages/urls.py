"""URL routes for packages and subscriptions."""
from django.urls import path

from packages import views

app_name = "packages"

urlpatterns = [
    path("api/packages", views.package_list, name="package-list"),
    path("api/packages/activate", views.package_activate, name="package-activate"),
]
