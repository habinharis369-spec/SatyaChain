
from django.db import models
from django.contrib.auth.models import User
import uuid
import hashlib
import json


class UserProfile(models.Model):

    ROLE_CHOICES = [
        ("SUPER_ADMIN", "Super Admin"),
        ("EVENT_ORGANIZER", "Event Organizer"),
        ("PUBLIC_VERIFIER", "Public Verifier"),
    ]

    APPROVAL_STATUS_CHOICES = [
        ("PENDING", "Pending Approval"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile"
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="EVENT_ORGANIZER"
    )

    approval_status = models.CharField(
        max_length=10,
        choices=APPROVAL_STATUS_CHOICES,
        default="PENDING"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"


class Event(models.Model):

    organizer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="organized_events"
    )

    event_name = models.CharField(
        max_length=200
    )

    description = models.TextField()

    event_date = models.DateField()

    venue = models.CharField(
        max_length=200
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.event_name


class CertificateTemplate(models.Model):

    DESIGN_STYLE_CHOICES = [
        ("MODERN", "Modern"),
        ("ACADEMIC", "Academic"),
        ("MINIMAL", "Minimal"),
        ("NAVY_GOLD", "Navy Blue & Gold"),
        ("TRADITIONAL", "Traditional"),
    ]

    QR_POSITION_CHOICES = [
        ("BOTTOM_RIGHT", "Bottom Right"),
        ("BOTTOM_LEFT", "Bottom Left"),
    ]

    SIGNATURE_MODE_CHOICES = [
        ("IMAGE", "Uploaded Signature Image"),
        ("MANUAL", "Manual Signature Line"),
        ("NONE", "No Signature"),
    ]

    organizer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="certificate_templates"
    )

    template_name = models.CharField(
        max_length=150
    )

    background_image = models.ImageField(
        upload_to="certificate_templates/backgrounds/"
    )

    logo_image = models.ImageField(
        upload_to="certificate_templates/logos/",
        blank=True,
        null=True
    )

    signature_image = models.ImageField(
        upload_to="certificate_templates/signatures/",
        blank=True,
        null=True
    )

    signature_mode = models.CharField(
        max_length=10,
        choices=SIGNATURE_MODE_CHOICES,
        default="NONE"
    )

    layout_config = models.JSONField(
        default=dict,
        blank=True
    )

    design_style = models.CharField(
        max_length=20,
        choices=DESIGN_STYLE_CHOICES,
        default="MODERN"
    )

    certificate_heading = models.CharField(
        max_length=200,
        default="CERTIFICATE OF ACHIEVEMENT"
    )

    text_color = models.CharField(
        max_length=7,
        default="#1B2A4A"
    )

    qr_position = models.CharField(
        max_length=20,
        choices=QR_POSITION_CHOICES,
        default="BOTTOM_RIGHT"
    )

    is_default = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.template_name} - {self.organizer.username}"


class DigitalCertificate(models.Model):

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="certificates"
    )

    participant_name = models.CharField(
        max_length=200
    )

    participant_email = models.EmailField()

    certificate_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    verification_hash = models.CharField(
        max_length=64,
        unique=True,
        blank=True
    )

    issued_at = models.DateTimeField(
        auto_now_add=True
    )

    is_valid = models.BooleanField(
        default=True
    )

    # Certificate revocation tracking
    revoked_at = models.DateTimeField(
        null=True,
        blank=True
    )

    revoked_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revoked_certificates"
    )

    revocation_reason = models.TextField(
        blank=True
    )

    def generate_verification_hash(self):

        certificate_data = {
            "certificate_id": str(self.certificate_id),
            "event_id": self.event_id,
            "participant_name": self.participant_name,
            "participant_email": self.participant_email,
        }

        certificate_json = json.dumps(
            certificate_data,
            sort_keys=True
        )

        return hashlib.sha256(
            certificate_json.encode("utf-8")
        ).hexdigest()

    def save(self, *args, **kwargs):

        if not self.verification_hash:
            self.verification_hash = (
                self.generate_verification_hash()
            )

        super().save(*args, **kwargs)

    def verify_integrity(self):

        expected_hash = self.generate_verification_hash()

        return self.verification_hash == expected_hash

    def __str__(self):
        return f"{self.participant_name} - {self.certificate_id}"


class OrganizerApprovalLog(models.Model):

    DECISION_CHOICES = [
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    organizer = models.ForeignKey(
        UserProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approval_logs",
    )

    organizer_username = models.CharField(
        max_length=150,
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organizer_approval_reviews",
    )

    reviewer_username = models.CharField(
        max_length=150,
    )

    decision = models.CharField(
        max_length=10,
        choices=DECISION_CHOICES,
    )

    reason = models.TextField(
        blank=True,
    )

    reviewed_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-reviewed_at"]

    def __str__(self):
        return (
            f"{self.organizer_username} - "
            f"{self.get_decision_display()}"
        )
