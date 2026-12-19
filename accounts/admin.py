
from django.contrib import admin, messages
from .models import UserProfile, DigitalCertificate


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "role",
        "approval_status",
        "created_at",
    )

    list_filter = (
        "role",
        "approval_status",
        "created_at",
    )

    search_fields = (
        "user__username",
        "user__email",
    )

    ordering = ("-created_at",)

    actions = [
        "approve_organizers",
        "reject_organizers",
    ]

    @admin.action(description="Approve selected Event Organizers")
    def approve_organizers(self, request, queryset):

        updated = queryset.filter(
            role="EVENT_ORGANIZER"
        ).update(
            approval_status="APPROVED"
        )

        self.message_user(
            request,
            f"{updated} Event Organizer(s) approved successfully.",
            messages.SUCCESS,
        )

    @admin.action(description="Reject selected Event Organizers")
    def reject_organizers(self, request, queryset):

        updated = queryset.filter(
            role="EVENT_ORGANIZER"
        ).update(
            approval_status="REJECTED"
        )

        self.message_user(
            request,
            f"{updated} Event Organizer(s) rejected.",
            messages.WARNING,
        )


@admin.register(DigitalCertificate)
class DigitalCertificateAdmin(admin.ModelAdmin):

    list_display = (
        "participant_name",
        "participant_email",
        "event",
        "certificate_id",
        "issued_at",
        "is_valid",
    )

    search_fields = (
        "participant_name",
        "participant_email",
        "certificate_id",
    )

    list_filter = (
        "is_valid",
        "issued_at",
    )

    ordering = ("-issued_at",)

    readonly_fields = (
        "certificate_id",
        "issued_at",
    )
