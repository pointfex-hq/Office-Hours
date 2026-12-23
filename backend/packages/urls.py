"""URL routes for packages app."""
from django.urls import path

from .views import MySubscriptionView, PackageListView, SelectPackageView

urlpatterns = [
    path("", PackageListView.as_view(), name="package-list"),
    path("select", SelectPackageView.as_view(), name="package-select"),
    path("me", MySubscriptionView.as_view(), name="package-me"),
]
