"""Package listing and subscription selection views."""
from django.db import transaction
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import PackageTier, UserSubscription
from .serializers import (
    PackageTierSerializer,
    SelectPackageSerializer,
    UserSubscriptionSerializer,
)


class PackageListView(APIView):
    """Public list of active subscription packages."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        tiers = PackageTier.objects.filter(is_active=True)
        return Response(PackageTierSerializer(tiers, many=True).data, status=status.HTTP_200_OK)


class SelectPackageView(APIView):
    """Select or switch the authenticated user's active package."""

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = SelectPackageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tier = serializer.validated_data["package_slug"]
        billing_ref = serializer.validated_data.get("billing_reference", "")

        UserSubscription.objects.filter(user=request.user, is_active=True).update(is_active=False)
        subscription = UserSubscription.objects.create(
            user=request.user,
            package=tier,
            billing_reference=billing_ref,
            is_active=True,
        )
        return Response(UserSubscriptionSerializer(subscription).data, status=status.HTTP_201_CREATED)


class MySubscriptionView(APIView):
    """Return the authenticated user's active subscription."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        subscription = (
            UserSubscription.objects.select_related("package")
            .filter(user=request.user, is_active=True)
            .first()
        )
        if not subscription:
            return Response({"detail": "No active subscription."}, status=status.HTTP_404_NOT_FOUND)
        return Response(UserSubscriptionSerializer(subscription).data, status=status.HTTP_200_OK)
