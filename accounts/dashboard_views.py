
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils.dateparse import parse_date
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

from datetime import datetime

import io
import json
import qrcode

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse

from django.db import transaction
from django.db.models import Q, Count
from django.utils import timezone
import uuid

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.utils import ImageReader

from .models import (
    UserProfile,
    Event,
    DigitalCertificate,
    CertificateTemplate,
    OrganizerApprovalLog,
)


@login_required
def dashboard_view(request):
    """
    Redirect users based on their SatyaChain role.
    """

    try:
        role = request.user.profile.role
    except Exception:
        return redirect("home")

    if role == "SUPER_ADMIN":
        return redirect("super_admin_dashboard")

    elif role == "EVENT_ORGANIZER":
        return redirect("event_organizer_dashboard")

    elif role == "PUBLIC_VERIFIER":
        return redirect("public_verifier_dashboard")

    return redirect("home")


@login_required
def super_admin_dashboard(request):
    """
    Super Admin dashboard with organizer approvals and platform analytics.
    """

    # Safely restrict this page to Super Admin users.
    try:
        if request.user.profile.role != "SUPER_ADMIN":
            return redirect("dashboard")
    except UserProfile.DoesNotExist:
        return redirect("home")

    # Organizer approval information.
    pending_organizers = (
        UserProfile.objects.filter(
            role="EVENT_ORGANIZER",
            approval_status="PENDING",
        )
        .select_related("user")
        .order_by("-created_at")
    )

    total_organizers = UserProfile.objects.filter(
        role="EVENT_ORGANIZER"
    ).count()

    total_users = UserProfile.objects.count()
    pending_count = pending_organizers.count()

    # Show the latest organizer approval decisions in a separate audit trail.
    # select_related avoids extra database queries for each history row.
    approval_history = (
        OrganizerApprovalLog.objects.select_related(
            "organizer",
            "reviewed_by",
        )
        .order_by("-reviewed_at")[:20]
    )

    # Institution-wide event and certificate statistics.
    total_events = Event.objects.count()
    total_certificates = DigitalCertificate.objects.count()

    valid_certificates = DigitalCertificate.objects.filter(
        is_valid=True
    ).count()

    # The current model stores validity as a Boolean. A False value means
    # invalid/revoked; it does not provide a separate verification-scan log.
    invalid_certificates = DigitalCertificate.objects.filter(
        is_valid=False
    ).count()

    # Recent platform activity.
    recent_events = (
        Event.objects.select_related("organizer")
        .order_by("-created_at")[:5]
    )

    recent_certificates = (
        DigitalCertificate.objects.select_related("event", "event__organizer")
        .order_by("-issued_at")[:5]
    )

    # Events with the highest number of issued certificates.
    top_events = (
        Event.objects.annotate(
            certificate_count=Count("certificates")
        )
        .order_by("-certificate_count", "event_name")[:5]
    )

    # Certificate issuance totals for the latest six calendar months,
    # including the current month.
    today = timezone.localdate()
    current_month_start = today.replace(day=1)

    monthly_certificate_labels = []
    monthly_certificate_counts = []

    for month_offset in range(5, -1, -1):
        month_index = (
            current_month_start.year * 12
            + current_month_start.month - 1
            - month_offset
        )
        year = month_index // 12
        month = month_index % 12 + 1

        month_start = today.replace(
            year=year,
            month=month,
            day=1,
        )

        if month == 12:
            next_month_start = month_start.replace(
                year=year + 1,
                month=1,
                day=1,
            )
        else:
            next_month_start = month_start.replace(
                month=month + 1,
                day=1,
            )

        # Use timezone-aware datetime boundaries instead of the __date
        # lookup. This avoids the MySQL timezone-conversion issue found
        # during testing, while keeping each month in the active timezone.
        month_start_datetime = timezone.make_aware(
            datetime.combine(month_start, datetime.min.time())
        )
        next_month_start_datetime = timezone.make_aware(
            datetime.combine(next_month_start, datetime.min.time())
        )

        monthly_count = DigitalCertificate.objects.filter(
            issued_at__gte=month_start_datetime,
            issued_at__lt=next_month_start_datetime,
        ).count()

        monthly_certificate_labels.append(
            month_start.strftime("%b %Y")
        )
        monthly_certificate_counts.append(monthly_count)

    context = {
        # Existing organizer approval and dashboard values.
        "pending_organizers": pending_organizers,
        "total_organizers": total_organizers,
        "total_users": total_users,
        "pending_count": pending_count,
        "approval_history": approval_history,

        # Institution-wide statistics.
        "total_events": total_events,
        "total_certificates": total_certificates,
        "valid_certificates": valid_certificates,
        "invalid_certificates": invalid_certificates,

        # Recent activity and event performance.
        "recent_events": recent_events,
        "recent_certificates": recent_certificates,
        "top_events": top_events,

        # Monthly chart data.
        "monthly_certificate_labels": monthly_certificate_labels,
        "monthly_certificate_counts": monthly_certificate_counts,
        "monthly_certificate_data": [
            {"label": label, "count": count}
            for label, count in zip(
                monthly_certificate_labels,
                monthly_certificate_counts,
            )
        ],
    }

    return render(
        request,
        "accounts/super_admin_dashboard.html",
        context,
    )


@login_required
def organizer_review_details(request, profile_id):
    """
    Display the stored registration details of an Event Organizer.
    Only Super Admin users may access this page.
    """

    try:
        if request.user.profile.role != "SUPER_ADMIN":
            messages.error(
                request,
                "You are not authorized to view this page."
            )
            return redirect("dashboard")

    except UserProfile.DoesNotExist:
        return redirect("home")

    organizer = get_object_or_404(
        UserProfile.objects.select_related("user"),
        id=profile_id,
        role="EVENT_ORGANIZER",
    )

    context = {
        # Keep the original variable and provide the names used by
        # organizer_review_details.html.
        "organizer": organizer,
        "organizer_profile": organizer,
        "organizer_user": organizer.user,
        "registration_date": organizer.created_at,
    }

    return render(
        request,
        "accounts/organizer_review_details.html",
        context,
    )


@login_required
@require_POST
def approve_organizer(request, profile_id):
    """
    Approve a pending Event Organizer and record the decision in the audit log.
    """

    try:
        if request.user.profile.role != "SUPER_ADMIN":
            return redirect("dashboard")
    except UserProfile.DoesNotExist:
        return redirect("home")

    organizer = get_object_or_404(
        UserProfile,
        id=profile_id,
        role="EVENT_ORGANIZER",
        approval_status="PENDING",
    )

    with transaction.atomic():
        organizer.approval_status = "APPROVED"
        organizer.save(update_fields=["approval_status"])

        OrganizerApprovalLog.objects.create(
            organizer=organizer,
            organizer_username=organizer.user.username,
            reviewed_by=request.user,
            reviewer_username=request.user.username,
            decision="APPROVED",
            reason="",
        )

    messages.success(
        request,
        f"Event Organizer '{organizer.user.username}' approved successfully.",
    )

    return redirect("super_admin_dashboard")


@login_required
@require_POST
def reject_organizer(request, profile_id):
    """
    Reject a pending Event Organizer and record the reason in the audit log.
    """

    try:
        if request.user.profile.role != "SUPER_ADMIN":
            return redirect("dashboard")
    except UserProfile.DoesNotExist:
        return redirect("home")

    organizer = get_object_or_404(
        UserProfile,
        id=profile_id,
        role="EVENT_ORGANIZER",
        approval_status="PENDING",
    )

    rejection_reason = request.POST.get("reason", "").strip()

    if not rejection_reason:
        messages.error(
            request,
            "Please provide a reason before rejecting an Event Organizer.",
        )
        return redirect("super_admin_dashboard")

    with transaction.atomic():
        organizer.approval_status = "REJECTED"
        organizer.save(update_fields=["approval_status"])

        OrganizerApprovalLog.objects.create(
            organizer=organizer,
            organizer_username=organizer.user.username,
            reviewed_by=request.user,
            reviewer_username=request.user.username,
            decision="REJECTED",
            reason=rejection_reason,
        )

    messages.warning(
        request,
        f"Event Organizer '{organizer.user.username}' rejected.",
    )

    return redirect("super_admin_dashboard")


@login_required
def event_organizer_dashboard(request):
    """
    Only approved Event Organizers can access their dashboard.
    Show events created by the logged-in organizer.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        return render(
            request,
            "accounts/login.html",
            {
                "approval_message": (
                    "Your Event Organizer account is awaiting "
                    "Super Admin approval."
                )
            },
            status=403,
        )

    my_events = Event.objects.filter(
        organizer=request.user
    ).order_by("-created_at")

    # Restrict every dashboard statistic to certificates issued for
    # events owned by the currently logged-in organizer.
    organizer_certificates = DigitalCertificate.objects.filter(
        event__organizer=request.user
    )

    total_certificates = organizer_certificates.count()

    # Participants are represented by certificate recipients. Count unique
    # email addresses so a participant with certificates for multiple events
    # is counted only once.
    total_participants = (
        organizer_certificates
        .values("participant_email")
        .distinct()
        .count()
    )

    # Count only certificates that are active and whose integrity hash passes.
    # This is a certificate-status metric, not a count of QR scans.
    valid_certificates = 0
    for certificate in organizer_certificates.only(
        "certificate_id",
        "event_id",
        "participant_name",
        "participant_email",
        "verification_hash",
        "is_valid",
    ).iterator():
        if certificate.is_valid and certificate.verify_integrity():
            valid_certificates += 1

    return render(
        request,
        "accounts/event_organizer_dashboard.html",
        {
            "my_events": my_events,
            "total_events": my_events.count(),
            "total_participants": total_participants,
            "total_certificates": total_certificates,
            "valid_certificates": valid_certificates,
        }
    )


@login_required
def organizer_participants(request):
    """
    Display certificate recipients for the logged-in approved organizer.
    Records are strictly limited to events owned by this organizer.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    my_events = Event.objects.filter(
        organizer=request.user
    ).order_by("-created_at")

    participants = (
        DigitalCertificate.objects.filter(
            event__organizer=request.user
        )
        .select_related("event")
        .order_by("-issued_at")
    )

    search_query = request.GET.get("search", "").strip()
    if search_query:
        participants = participants.filter(
            Q(participant_name__icontains=search_query)
            | Q(participant_email__icontains=search_query)
        )

    selected_event = request.GET.get("event", "").strip()
    if selected_event:
        try:
            selected_event_id = int(selected_event)
            participants = participants.filter(
                event_id=selected_event_id
            )
        except (ValueError, TypeError):
            selected_event = ""

    total_participants = (
        participants.values("participant_email")
        .distinct()
        .count()
    )

    context = {
        "participants": participants,
        "my_events": my_events,
        "search_query": search_query,
        "selected_event": selected_event,
        "total_participants": total_participants,
        "total_recipient_records": participants.count(),
    }

    return render(
        request,
        "accounts/organizer_participants.html",
        context,
    )


@login_required
def organizer_verification(request):
    """
    Display certificates issued for events owned by the logged-in
    approved organizer, with links to their public verification pages.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    my_events = Event.objects.filter(
        organizer=request.user
    ).order_by("-created_at")

    # Always restrict this list to certificates belonging to this organizer.
    certificates = (
        DigitalCertificate.objects.filter(
            event__organizer=request.user
        )
        .select_related("event")
        .order_by("-issued_at")
    )

    # Search by participant name, email, or a complete certificate UUID.
    search_query = request.GET.get("search", "").strip()
    if search_query:
        search_filter = (
            Q(participant_name__icontains=search_query)
            | Q(participant_email__icontains=search_query)
        )

        try:
            certificate_uuid = uuid.UUID(search_query)
            search_filter |= Q(certificate_id=certificate_uuid)
        except (ValueError, TypeError, AttributeError):
            pass

        certificates = certificates.filter(search_filter)

    # Apply an event filter only to the already organizer-scoped queryset.
    selected_event = request.GET.get("event", "").strip()
    if selected_event:
        try:
            selected_event_id = int(selected_event)
            certificates = certificates.filter(event_id=selected_event_id)
        except (ValueError, TypeError):
            selected_event = ""

    # Prepare integrity and validity information for the verification table.
    certificate_rows = []
    verified_count = 0
    revoked_count = 0
    integrity_failed_count = 0

    for certificate in certificates:
        integrity_ok = certificate.verify_integrity()
        is_verified = certificate.is_valid and integrity_ok

        if is_verified:
            verified_count += 1
        elif not certificate.is_valid:
            revoked_count += 1
        else:
            integrity_failed_count += 1

        certificate_rows.append({
            "certificate": certificate,
            "integrity_ok": integrity_ok,
            "is_verified": is_verified,
        })

    context = {
        "certificate_rows": certificate_rows,
        "my_events": my_events,
        "search_query": search_query,
        "selected_event": selected_event,
        "total_certificates": len(certificate_rows),
        "verified_count": verified_count,
        "revoked_count": revoked_count,
        "integrity_failed_count": integrity_failed_count,
    }

    return render(
        request,
        "accounts/organizer_verification.html",
        context,
    )


@login_required
def create_event(request):

    """
    Allow an approved Event Organizer to create an event.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    if request.method == "POST":

        event_name = request.POST.get("event_name", "").strip()
        description = request.POST.get("description", "").strip()
        event_date_text = request.POST.get("event_date", "").strip()
        venue = request.POST.get("venue", "").strip()

        event_date = parse_date(event_date_text)

        if not event_name or not description or not event_date or not venue:

            messages.error(
                request,
                "Please fill in all fields with valid information."
            )

            return render(
                request,
                "accounts/create_event.html",
                {
                    "event_name": event_name,
                    "description": description,
                    "event_date": event_date_text,
                    "venue": venue,
                }
            )

        Event.objects.create(
            organizer=request.user,
            event_name=event_name,
            description=description,
            event_date=event_date,
            venue=venue,
        )

        messages.success(
            request,
            f"Event '{event_name}' created successfully!"
        )

        return redirect("event_organizer_dashboard")

    return render(
        request,
        "accounts/create_event.html"
    )


@login_required
def edit_event(request, event_id):
    """
    Allow an approved Event Organizer to edit their own event.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    event = get_object_or_404(
        Event,
        id=event_id,
        organizer=request.user
    )

    if request.method == "POST":

        event_name = request.POST.get("event_name", "").strip()
        description = request.POST.get("description", "").strip()
        event_date_text = request.POST.get("event_date", "").strip()
        venue = request.POST.get("venue", "").strip()

        event_date = parse_date(event_date_text)

        if not event_name or not description or not event_date or not venue:

            messages.error(
                request,
                "Please fill in all fields with valid information."
            )

            return render(
                request,
                "accounts/edit_event.html",
                {
                    "event": event,
                    "event_name": event_name,
                    "description": description,
                    "event_date": event_date_text,
                    "venue": venue,
                }
            )

        event.event_name = event_name
        event.description = description
        event.event_date = event_date
        event.venue = venue

        event.save()

        messages.success(
            request,
            f"Event '{event.event_name}' updated successfully!"
        )

        return redirect("event_organizer_dashboard")

    return render(
        request,
        "accounts/edit_event.html",
        {
            "event": event,
            "event_name": event.event_name,
            "description": event.description,
            "event_date": event.event_date,
            "venue": event.venue,
        }
    )


@login_required
@require_POST
def delete_event(request, event_id):
    """
    Allow an approved Event Organizer to delete their own event.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    event = get_object_or_404(
        Event,
        id=event_id,
        organizer=request.user
    )

    event_name = event.event_name

    event.delete()

    messages.success(
        request,
        f"Event '{event_name}' deleted successfully!"
    )

    return redirect("event_organizer_dashboard")


@login_required
def public_verifier_dashboard(request):
    """
    Public Verifier dashboard.
    """

    if request.user.profile.role != "PUBLIC_VERIFIER":
        return redirect("dashboard")

    return render(
        request,
        "accounts/public_verifier_dashboard.html"
    )


@login_required
def download_bulk_excel_template(request):
    """
    Download an Excel template for bulk certificate generation.
    Only approved Event Organizers can access this feature.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Participants"

    worksheet.append([
        "Participant Name",
        "Participant Email",
    ])

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="1B2A4A",
    )

    for cell in worksheet[1]:
        cell.font = Font(
            bold=True,
            color="FFFFFF",
        )
        cell.fill = header_fill
        cell.alignment = Alignment(
            horizontal="center",
        )

    worksheet.column_dimensions["A"].width = 30
    worksheet.column_dimensions["B"].width = 38

    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = "A1:B1"

    excel_buffer = io.BytesIO()
    workbook.save(excel_buffer)
    excel_buffer.seek(0)

    response = HttpResponse(
        excel_buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )

    response["Content-Disposition"] = (
        'attachment; filename="SatyaChain_Participants_Template.xlsx"'
    )

    return response


@login_required
def issue_certificate(request):
    """
    Allow approved Event Organizers to issue certificates
    for their own events and view their issued certificates.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    my_events = Event.objects.filter(
        organizer=request.user
    ).order_by("-created_at")

    my_certificates = DigitalCertificate.objects.filter(
        event__organizer=request.user
    ).select_related("event").order_by("-id")

    if request.method == "POST":

        event_id = request.POST.get("event_id", "").strip()

        participant_name = request.POST.get(
            "participant_name", ""
        ).strip()

        participant_email = request.POST.get(
            "participant_email", ""
        ).strip()

        if not event_id or not participant_name or not participant_email:

            messages.error(
                request,
                "Please fill in all certificate details."
            )

            return render(
                request,
                "accounts/issue_certificate.html",
                {
                    "my_events": my_events,
                    "my_certificates": my_certificates,
                    "participant_name": participant_name,
                    "participant_email": participant_email,
                }
            )

        try:
            event_id = int(event_id)

        except ValueError:

            messages.error(
                request,
                "Please select a valid event."
            )

            return render(
                request,
                "accounts/issue_certificate.html",
                {
                    "my_events": my_events,
                    "my_certificates": my_certificates,
                    "participant_name": participant_name,
                    "participant_email": participant_email,
                }
            )

        try:
            validate_email(participant_email)

        except ValidationError:

            messages.error(
                request,
                "Please enter a valid participant email address."
            )

            return render(
                request,
                "accounts/issue_certificate.html",
                {
                    "my_events": my_events,
                    "my_certificates": my_certificates,
                    "participant_name": participant_name,
                    "participant_email": participant_email,
                }
            )

        event = get_object_or_404(
            Event,
            id=event_id,
            organizer=request.user
        )

        certificate = DigitalCertificate.objects.create(
            event=event,
            participant_name=participant_name,
            participant_email=participant_email,
            verification_hash="",
        )

        messages.success(
            request,
            (
                f"Certificate issued successfully to "
                f"{participant_name}. "
                f"Certificate ID: {certificate.certificate_id}"
            )
        )

        return redirect("issue_certificate")

    return render(
        request,
        "accounts/issue_certificate.html",
        {
            "my_events": my_events,
            "my_certificates": my_certificates,
        }
    )

def _draw_certificate_pdf(certificate, template):
    """Render an individual or bulk certificate using one shared layout."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    page_width, page_height = landscape(A4)
    pdf_buffer = io.BytesIO()
    pdf = canvas.Canvas(pdf_buffer, pagesize=(page_width, page_height))
    margin = 28

    layout = template.layout_config if template and isinstance(template.layout_config, dict) else {}
    defaults = {
        "heading": {"x": 50, "y": 76, "font_size": 28, "width": 90},
        "participant": {"x": 50, "y": 48, "font_size": 30, "width": 80},
        "description": {"x": 50, "y": 39, "font_size": 14, "width": 80},
        "event_name": {"x": 50, "y": 32, "font_size": 20, "width": 80},
        "event_date": {"x": 50, "y": 26, "font_size": 12, "width": 70},
        "venue": {"x": 50, "y": 22, "font_size": 12, "width": 70},
        "signature": {"x": 82, "y": 12, "width": 15},
        "qr": {"x": 92, "y": 5, "size": 62},
    }

    def number(section, key, low, high):
        value = layout.get(section, {}).get(key, defaults[section][key])
        try:
            value = float(value)
        except (TypeError, ValueError):
            value = defaults[section][key]
        return max(low, min(high, value))

    def point(section, key, page_extent, low=0, high=100):
        return page_extent * number(section, key, low, high) / 100

    def draw_text(section, value, font, color, min_size=6, max_size=72):
        x = point(section, "x", page_width)
        y = point(section, "y", page_height)
        size = number(section, "font_size", min_size, max_size)
        width = page_width * number(section, "width", 10, 100) / 100
        value = str(value or "")
        # Fit long text to the configured width without changing its content.
        while size > min_size and stringWidth(value, font, size) > width:
            size -= 0.5
        pdf.setFont(font, size)
        pdf.setFillColorRGB(*color)
        pdf.drawCentredString(x, y, value)

    # Background or fallback double border.
    background_ok = False
    if template and template.background_image:
        try:
            pdf.drawImage(ImageReader(template.background_image.path), 0, 0,
                          width=page_width, height=page_height,
                          preserveAspectRatio=False, mask="auto")
            background_ok = True
        except (OSError, ValueError, TypeError):
            background_ok = False
    if not background_ok:
        pdf.setLineWidth(3)
        pdf.setStrokeColorRGB(0.08, 0.20, 0.38)
        pdf.rect(margin, margin, page_width - 2 * margin, page_height - 2 * margin)
        pdf.setLineWidth(1)
        pdf.setStrokeColorRGB(0.35, 0.55, 0.78)
        pdf.rect(margin + 8, margin + 8,
                 page_width - 2 * (margin + 8), page_height - 2 * (margin + 8))

    raw_color = template.text_color if template and template.text_color else "#1B2A4A"
    try:
        color_hex = raw_color.lstrip("#")
        if len(color_hex) != 6:
            raise ValueError
        text_rgb = tuple(int(color_hex[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except (ValueError, TypeError):
        text_rgb = (0.08, 0.20, 0.38)
    dark_rgb = (0.25, 0.25, 0.25)

    # Logo remains centered near the top of the certificate.
    if template and template.logo_image:
        try:
            pdf.drawImage(ImageReader(template.logo_image.path), page_width / 2 - 35,
                          page_height - 95, width=70, height=50,
                          preserveAspectRatio=True, mask="auto", anchor="c")
        except (OSError, ValueError, TypeError):
            pass

    heading = template.certificate_heading if template and template.certificate_heading else "CERTIFICATE OF ACHIEVEMENT"
    draw_text("heading", heading, "Helvetica-Bold", text_rgb, 10, 48)

    draw_text("participant", certificate.participant_name, "Helvetica-Bold", text_rgb, 6, 72)
    draw_text("description", "For successfully participating in", "Helvetica", dark_rgb, 6, 48)
    draw_text("event_name", certificate.event.event_name, "Helvetica-Bold", text_rgb, 6, 60)
    draw_text("event_date", f"Event Date: {certificate.event.event_date}", "Helvetica", dark_rgb, 6, 36)
    draw_text("venue", f"Venue: {certificate.event.venue}", "Helvetica", dark_rgb, 6, 36)

    # Optional organizer signature: image, manual line, or none.
    signature_mode = getattr(template, "signature_mode", "NONE") if template else "NONE"
    if signature_mode == "IMAGE" and template and template.signature_image:
        try:
            sx = point("signature", "x", page_width)
            sy = point("signature", "y", page_height)
            sw = page_width * number("signature", "width", 5, 40) / 100
            sh = sw * 0.38
            pdf.drawImage(ImageReader(template.signature_image.path), sx - sw / 2, sy,
                          width=sw, height=sh, preserveAspectRatio=True, mask="auto", anchor="c")
        except (OSError, ValueError, TypeError):
            pass
    elif signature_mode == "MANUAL":
        sx = point("signature", "x", page_width)
        sy = point("signature", "y", page_height)
        sw = page_width * number("signature", "width", 5, 40) / 100
        pdf.setStrokeColorRGB(*text_rgb)
        pdf.setLineWidth(1)
        pdf.line(sx - sw / 2, sy + 8, sx + sw / 2, sy + 8)
        pdf.setFillColorRGB(*dark_rgb)
        pdf.setFont("Helvetica", 8)
        pdf.drawCentredString(sx, sy - 4, "Authorized Signature")

    # QR image always points to the public verification endpoint.
    base_url = settings.SATYACHAIN_BASE_URL.rstrip("/")
    verification_path = reverse("verify_certificate", args=[certificate.certificate_id])
    verification_url = f"{base_url}{verification_path}"
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_H,
                       box_size=8, border=3)
    qr.add_data(verification_url)
    qr.make(fit=True)
    qr_image = qr.make_image(fill_color="black", back_color="white")
    qr_buffer = io.BytesIO()
    qr_image.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    qr_size = number("qr", "size", 30, 120)
    qr_position = template.qr_position if template and template.qr_position else "BOTTOM_RIGHT"

    # Older saved templates only stored QR size and side. Keep their original
    # left/right placement unless custom x/y coordinates were saved.
    legacy_x = 8 if qr_position == "BOTTOM_LEFT" else 92
    qr_x_center = (
        point("qr", "x", page_width, 0, 100)
        if "x" in layout.get("qr", {})
        else page_width * legacy_x / 100
    )
    requested_qr_y = (
        point("qr", "y", page_height, 0, 100)
        if "y" in layout.get("qr", {})
        else margin + 50
    )

    # Keep the QR and its caption safely inside the certificate border.
    # The organizer's slider still controls the position within this safe area.
    qr_x = max(
        margin + 8,
        min(page_width - qr_size - margin - 8, qr_x_center - qr_size / 2),
    )
    minimum_qr_y = margin + 42
    maximum_qr_y = page_height - qr_size - margin - 12
    qr_y = max(minimum_qr_y, min(maximum_qr_y, requested_qr_y))

    # Place the verification text beside the QR and vertically center the
    # three lines against it. This gives the ID/hash more breathing room and
    # keeps the text block away from the bottom caption and certificate border.
    if qr_x < page_width / 2:
        details_x = qr_x + qr_size + 18
        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColorRGB(*text_rgb)
        pdf.drawString(
            details_x,
            qr_y + qr_size * 0.76,
            "CERTIFICATE VERIFICATION DETAILS",
        )
        pdf.setFont("Helvetica", 7)
        pdf.setFillColorRGB(*dark_rgb)
        pdf.drawString(
            details_x,
            qr_y + qr_size * 0.50,
            f"Certificate ID: {certificate.certificate_id}",
        )
        pdf.drawString(
            details_x,
            qr_y + qr_size * 0.24,
            f"Verification Hash: {certificate.verification_hash}",
        )
    else:
        details_x = qr_x - 18
        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColorRGB(*text_rgb)
        pdf.drawRightString(
            details_x,
            qr_y + qr_size * 0.76,
            "CERTIFICATE VERIFICATION DETAILS",
        )
        pdf.setFont("Helvetica", 7)
        pdf.setFillColorRGB(*dark_rgb)
        pdf.drawRightString(
            details_x,
            qr_y + qr_size * 0.50,
            f"Certificate ID: {certificate.certificate_id}",
        )
        pdf.drawRightString(
            details_x,
            qr_y + qr_size * 0.24,
            f"Verification Hash: {certificate.verification_hash}",
        )

    pdf.drawImage(
        ImageReader(qr_buffer),
        qr_x,
        qr_y,
        width=qr_size,
        height=qr_size,
        preserveAspectRatio=True,
        mask="auto",
    )
    pdf.setFont("Helvetica-Bold", 7)
    pdf.setFillColorRGB(*text_rgb)
    pdf.drawCentredString(
        qr_x + qr_size / 2,
        qr_y - 14,
        "SCAN TO VERIFY",
    )
    pdf.showPage()
    pdf.save()
    pdf_buffer.seek(0)
    return pdf_buffer.getvalue()


@login_required
def download_certificate(request, certificate_id):
    """Download a valid certificate PDF using the organizer's default design."""
    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")
    if request.user.profile.approval_status != "APPROVED":
        messages.error(request, "Your Event Organizer account is not approved yet.")
        return redirect("dashboard")

    certificate = get_object_or_404(
        DigitalCertificate,
        certificate_id=certificate_id,
        event__organizer=request.user,
    )
    if not certificate.is_valid or not certificate.verify_integrity():
        messages.error(request, "This certificate is invalid or its integrity check failed.")
        return redirect("issue_certificate")

    template = CertificateTemplate.objects.filter(
        organizer=request.user, is_default=True
    ).first()
    pdf_data = _draw_certificate_pdf(certificate, template)
    response = HttpResponse(pdf_data, content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="SatyaChain_Certificate_{certificate.certificate_id}.pdf"'
    )
    return response


def verify_certificate(request, certificate_id):
    """
    Verify a certificate's validity and integrity.

    This view is public, so visitors do not need to log in.
    """

    certificate = get_object_or_404(
        DigitalCertificate,
        certificate_id=certificate_id,
    )

    integrity_ok = certificate.verify_integrity()
    is_verified = certificate.is_valid and integrity_ok

    return render(
        request,
        "accounts/verify_certificate.html",
        {
            "certificate": certificate,
            "is_verified": is_verified,
            "integrity_ok": integrity_ok,
        },
    )


@login_required
@transaction.atomic
def certificate_design_studio(request):
    """Create, edit, and manage reusable certificate templates."""
    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")
    if request.user.profile.approval_status != "APPROVED":
        messages.error(request, "Your Event Organizer account is not approved yet.")
        return redirect("dashboard")

    default_layout = {
        "heading": {"x": 50, "y": 76, "font_size": 28, "width": 90},
        "participant": {"x": 50, "y": 48, "font_size": 30, "width": 80},
        "description": {"x": 50, "y": 39, "font_size": 14, "width": 80},
        "event_name": {"x": 50, "y": 32, "font_size": 20, "width": 80},
        "event_date": {"x": 50, "y": 26, "font_size": 12, "width": 70},
        "venue": {"x": 50, "y": 22, "font_size": 12, "width": 70},
        "signature": {"x": 82, "y": 12, "width": 15},
        "qr": {"x": 92, "y": 5, "size": 62},
    }
    layout_limits = {
        "heading": {"x": (0, 100), "y": (0, 100), "font_size": (10, 48), "width": (10, 100)},
        "participant": {"x": (0, 100), "y": (0, 100), "font_size": (6, 72), "width": (10, 100)},
        "description": {"x": (0, 100), "y": (0, 100), "font_size": (6, 48), "width": (10, 100)},
        "event_name": {"x": (0, 100), "y": (0, 100), "font_size": (6, 60), "width": (10, 100)},
        "event_date": {"x": (0, 100), "y": (0, 100), "font_size": (6, 36), "width": (10, 100)},
        "venue": {"x": (0, 100), "y": (0, 100), "font_size": (6, 36), "width": (10, 100)},
        "signature": {"x": (0, 100), "y": (0, 100), "width": (5, 40)},
        "qr": {"x": (0, 100), "y": (0, 100), "size": (30, 120)},
    }

    def safe_layout_number(section, key, default, minimum, maximum):
        try:
            value = float(section.get(key, default))
        except (TypeError, ValueError):
            return default
        if not minimum <= value <= maximum:
            return default
        return int(value) if value.is_integer() else value

    # A separate small POST action makes an existing template the default
    # without creating a duplicate or requiring image re-uploads.
    if request.method == "POST" and request.POST.get("action") == "set_default":
        template_id = request.POST.get("template_id", "").strip()
        template = get_object_or_404(
            CertificateTemplate, pk=template_id, organizer=request.user
        )
        CertificateTemplate.objects.filter(
            organizer=request.user, is_default=True
        ).exclude(pk=template.pk).update(is_default=False)
        if not template.is_default:
            template.is_default = True
            template.save(update_fields=["is_default"])
        messages.success(request, f"'{template.template_name}' is now your default certificate template.")
        return redirect("certificate_design_studio")

    editing_template = None
    edit_id = request.POST.get("template_id") if request.method == "POST" else request.GET.get("edit")
    if edit_id and (request.method != "POST" or request.POST.get("action") != "set_default"):
        editing_template = get_object_or_404(
            CertificateTemplate, pk=edit_id, organizer=request.user
        )

    if request.method == "POST" and request.POST.get("action") != "set_default":
        template_name = request.POST.get("template_name", "").strip()
        certificate_heading = request.POST.get("certificate_heading", "CERTIFICATE OF ACHIEVEMENT").strip()
        design_style = request.POST.get("design_style", "MODERN")
        text_color = request.POST.get("text_color", "#1B2A4A").strip()
        qr_position = request.POST.get("qr_position", "BOTTOM_RIGHT")
        signature_mode = request.POST.get("signature_mode", "NONE")
        background_upload = request.FILES.get("background_image")
        logo_upload = request.FILES.get("logo_image")
        signature_upload = request.FILES.get("signature_image")
        is_default = request.POST.get("is_default") == "on"

        valid_design_styles = {choice[0] for choice in CertificateTemplate.DESIGN_STYLE_CHOICES}
        valid_qr_positions = {choice[0] for choice in CertificateTemplate.QR_POSITION_CHOICES}
        valid_signature_modes = {"IMAGE", "MANUAL", "NONE"}
        raw_layout = request.POST.get("layout_config", "").strip()
        try:
            submitted_layout = json.loads(raw_layout) if raw_layout else {}
        except (json.JSONDecodeError, TypeError):
            submitted_layout = None

        # Editing keeps existing files unless the organizer explicitly removes
        # them. A replacement upload takes priority over a removal checkbox.
        remove_logo = bool(
            editing_template
            and request.POST.get("remove_logo") == "on"
            and not logo_upload
        )
        remove_signature = bool(
            editing_template
            and request.POST.get("remove_signature") == "on"
            and not signature_upload
        )

        background_to_save = background_upload or (
            editing_template.background_image if editing_template else None
        )
        signature_to_save = signature_upload or (
            None
            if remove_signature
            else (editing_template.signature_image if editing_template else None)
        )

        errors = []
        if not template_name or not certificate_heading:
            errors.append("Please enter the template name and certificate heading.")
        if not background_to_save:
            errors.append("Please upload a certificate background image.")
        if design_style not in valid_design_styles:
            errors.append("Please select a valid certificate design style.")
        if qr_position not in valid_qr_positions:
            errors.append("Please select a valid QR code position.")
        if signature_mode not in valid_signature_modes:
            errors.append("Please select a valid signature mode.")
        if (len(text_color) != 7 or not text_color.startswith("#") or
                any(char not in "0123456789abcdefABCDEF" for char in text_color[1:])):
            errors.append("Please select a valid hexadecimal text color.")
        if not isinstance(submitted_layout, dict):
            errors.append("The certificate layout settings are invalid. Please refresh the page and try again.")
        if signature_mode == "IMAGE" and not signature_to_save:
            errors.append("Please upload a signature image or choose another signature mode.")
        for uploaded, label in ((background_upload, "Background"), (logo_upload, "Logo"), (signature_upload, "Signature")):
            if uploaded and (not uploaded.content_type or not uploaded.content_type.startswith("image/")):
                errors.append(f"{label} file must be an image.")
            if uploaded and uploaded.size > 5 * 1024 * 1024:
                errors.append(f"{label} image must be smaller than 5 MB.")

        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            layout_config = {}
            for section_name, section_defaults in default_layout.items():
                submitted_section = submitted_layout.get(section_name, {})
                if not isinstance(submitted_section, dict):
                    submitted_section = {}
                clean_section = {}
                for key, default_value in section_defaults.items():
                    minimum, maximum = layout_limits[section_name][key]
                    clean_section[key] = safe_layout_number(
                        submitted_section, key, default_value, minimum, maximum
                    )
                layout_config[section_name] = clean_section

            if is_default:
                CertificateTemplate.objects.filter(
                    organizer=request.user, is_default=True
                ).exclude(pk=editing_template.pk if editing_template else None).update(is_default=False)

            if editing_template:
                template = editing_template
                template.template_name = template_name
                template.certificate_heading = certificate_heading
                template.design_style = design_style
                template.text_color = text_color
                template.qr_position = qr_position
                template.signature_mode = signature_mode
                template.layout_config = layout_config
                template.is_default = is_default
                if background_upload:
                    template.background_image = background_upload

                # Keep uploaded replacements; otherwise clear fields selected
                # for removal. Delete the old stored files only after the DB
                # transaction commits so a rollback cannot leave broken refs.
                old_logo_name = None
                old_logo_storage = None
                old_signature_name = None
                old_signature_storage = None

                if logo_upload:
                    template.logo_image = logo_upload
                elif remove_logo and template.logo_image:
                    old_logo_name = template.logo_image.name
                    old_logo_storage = template.logo_image.storage
                    template.logo_image = None

                if signature_upload:
                    template.signature_image = signature_upload
                elif remove_signature and template.signature_image:
                    old_signature_name = template.signature_image.name
                    old_signature_storage = template.signature_image.storage
                    template.signature_image = None

                template.save()

                if old_logo_name and old_logo_storage:
                    transaction.on_commit(
                        lambda storage=old_logo_storage, name=old_logo_name: storage.delete(name)
                    )
                if old_signature_name and old_signature_storage:
                    transaction.on_commit(
                        lambda storage=old_signature_storage, name=old_signature_name: storage.delete(name)
                    )

                action_word = "updated"
            else:
                template = CertificateTemplate.objects.create(
                    organizer=request.user,
                    template_name=template_name,
                    background_image=background_upload,
                    logo_image=logo_upload,
                    signature_image=signature_upload,
                    signature_mode=signature_mode,
                    layout_config=layout_config,
                    design_style=design_style,
                    certificate_heading=certificate_heading,
                    text_color=text_color,
                    qr_position=qr_position,
                    is_default=is_default,
                )
                action_word = "saved"

            messages.success(request, f"Certificate template '{template.template_name}' {action_word} successfully!")
            return redirect("certificate_design_studio")

    my_templates = CertificateTemplate.objects.filter(organizer=request.user).order_by("-created_at")
    return render(
        request,
        "accounts/certificate_design_studio.html",
        {
            "my_templates": my_templates,
            "editing_template": editing_template,
            "default_layout": default_layout,
        },
    )


@login_required
def bulk_certificate_upload(request):
    """
    Upload and validate an Excel participant list.

    This is the first stage of bulk certificate generation.
    It previews participant rows before certificates are issued.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    my_events = Event.objects.filter(
        organizer=request.user
    ).order_by("-created_at")

    if request.method == "POST":

        uploaded_file = request.FILES.get("participant_file")
        event_id = request.POST.get("event_id", "").strip()

        if not uploaded_file:
            messages.error(
                request,
                "Please select an Excel participant file."
            )
            return redirect("event_organizer_dashboard")

        if not uploaded_file.name.lower().endswith(".xlsx"):
            messages.error(
                request,
                "Please upload an Excel .xlsx file."
            )
            return redirect("event_organizer_dashboard")

        if uploaded_file.size > 5 * 1024 * 1024:
            messages.error(
                request,
                "The Excel file must be smaller than 5 MB."
            )
            return redirect("event_organizer_dashboard")

        try:
            event = get_object_or_404(
                Event,
                id=int(event_id),
                organizer=request.user
            )
        except (ValueError, TypeError):
            messages.error(
                request,
                "Please select a valid event."
            )
            return redirect("event_organizer_dashboard")

        workbook = None

        try:
            workbook = load_workbook(
                uploaded_file,
                read_only=True,
                data_only=True
            )

            worksheet = workbook.active

            headers = [
                str(cell.value).strip().lower()
                if cell.value is not None else ""
                for cell in worksheet[1]
            ]

            if (
                len(headers) < 2
                or headers[0] != "participant name"
                or headers[1] != "participant email"
            ):
                messages.error(
                    request,
                    "The Excel headings must be Participant Name "
                    "and Participant Email."
                )
                return redirect("event_organizer_dashboard")

            preview_rows = []
            email_occurrences = {}
            row_count = 0

            # Read participant records.
            for row_number, row in enumerate(
                worksheet.iter_rows(min_row=2, values_only=True),
                start=2
            ):
                name = (
                    str(row[0]).strip()
                    if len(row) > 0 and row[0] is not None
                    else ""
                )

                email = (
                    str(row[1]).strip()
                    if len(row) > 1 and row[1] is not None
                    else ""
                )

                if not name and not email:
                    continue

                row_count += 1

                if row_count > 500:
                    messages.error(
                        request,
                        "A maximum of 500 participant rows is allowed."
                    )
                    return redirect("event_organizer_dashboard")

                errors = []

                if not name:
                    errors.append("Participant name is missing.")

                if not email:
                    errors.append("Participant email is missing.")
                else:
                    try:
                        validate_email(email)
                    except ValidationError:
                        errors.append("Invalid email address.")

                normalized_email = email.lower()

                if normalized_email:
                    email_occurrences[normalized_email] = (
                        email_occurrences.get(normalized_email, 0) + 1
                    )

                preview_rows.append({
                    "row_number": row_number,
                    "participant_name": name,
                    "participant_email": email,
                    "valid": len(errors) == 0,
                    "errors": errors,
                })

            if not preview_rows:
                messages.error(
                    request,
                    "No participant records were found in the Excel file."
                )
                return redirect("event_organizer_dashboard")

            # Mark every occurrence of a duplicate email as invalid.
            for participant in preview_rows:
                normalized_email = (
                    participant["participant_email"].lower()
                )

                if (
                    normalized_email
                    and email_occurrences.get(normalized_email, 0) > 1
                ):
                    participant["errors"].append(
                        "Duplicate email in Excel file."
                    )
                    participant["valid"] = False

            # Check for participants who already have certificates
            # for this selected event.
            existing_emails = set(
                DigitalCertificate.objects.filter(
                    event=event
                ).values_list("participant_email", flat=True)
            )

            existing_emails = {
                email.lower() for email in existing_emails
            }

            for participant in preview_rows:
                normalized_email = (
                    participant["participant_email"].lower()
                )

                if (
                    normalized_email
                    and normalized_email in existing_emails
                ):
                    participant["errors"].append(
                        "A certificate already exists for this email "
                        "in the selected event."
                    )
                    participant["valid"] = False

            request.session["bulk_upload_preview"] = {
                "event_id": event.id,
                "event_name": event.event_name,
                "rows": preview_rows,
                "organizer_id": request.user.id,
            }

            return render(
                request,
                "accounts/bulk_certificate_preview.html",
                {
                    "event": event,
                    "preview_rows": preview_rows,
                    "valid_count": sum(
                        1 for row in preview_rows if row["valid"]
                    ),
                    "invalid_count": sum(
                        1 for row in preview_rows if not row["valid"]
                    ),
                }
            )

        except Exception:
            messages.error(
                request,
                "The Excel file could not be read. "
                "Please check the file and try again."
            )
            return redirect("event_organizer_dashboard")

        finally:
            if workbook is not None:
                workbook.close()

    return render(
        request,
        "accounts/bulk_certificate_upload.html",
        {
            "my_events": my_events,
        }
    )

def _build_bulk_certificate_pdf(certificate, template):
    """Build a bulk certificate with exactly the same design as an individual PDF."""
    return _draw_certificate_pdf(certificate, template)


@login_required
@require_POST
def bulk_certificate_generate(request):
    """
    Generate individual PDF certificates for valid preview rows,
    package them into a ZIP file, and include a CSV report.
    """

    from django.db import transaction
    import zipfile
    import csv

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    preview = request.session.get("bulk_upload_preview")

    if not preview:
        messages.error(
            request,
            "Your participant preview has expired. Please upload the Excel file again."
        )
        return redirect("bulk_certificate_upload")

    if preview.get("organizer_id") != request.user.id:
        messages.error(
            request,
            "This participant preview does not belong to your account."
        )
        return redirect("bulk_certificate_upload")

    event = get_object_or_404(
        Event,
        id=preview.get("event_id"),
        organizer=request.user,
    )

    template = CertificateTemplate.objects.filter(
        organizer=request.user,
        is_default=True,
    ).first()

    rows = preview.get("rows", [])

    if not rows:
        messages.error(
            request,
            "There are no participant records to generate."
        )
        return redirect("bulk_certificate_upload")

    zip_buffer = io.BytesIO()
    report_rows = []
    generated_count = 0

    try:
        with transaction.atomic():
            with zipfile.ZipFile(
                zip_buffer,
                mode="w",
                compression=zipfile.ZIP_DEFLATED,
            ) as zip_file:

                used_emails = set()

                for row in rows:
                    name = str(
                        row.get("participant_name", "")
                    ).strip()

                    email = str(
                        row.get("participant_email", "")
                    ).strip()

                    errors = []

                    if not row.get("valid"):
                        errors.extend(row.get("errors", []))

                    if not name:
                        errors.append("Participant name is missing.")

                    if not email:
                        errors.append("Participant email is missing.")
                    else:
                        try:
                            validate_email(email)
                        except ValidationError:
                            errors.append("Invalid email address.")

                    normalized_email = email.lower()

                    if normalized_email in used_emails:
                        errors.append("Duplicate email in upload.")
                    elif normalized_email:
                        used_emails.add(normalized_email)

                    already_exists = (
                        DigitalCertificate.objects.filter(
                            event=event,
                            participant_email__iexact=email,
                        ).exists()
                        if email else False
                    )

                    if already_exists:
                        errors.append(
                            "A certificate already exists for this email."
                        )

                    if errors:
                        report_rows.append({
                            "Participant Name": name,
                            "Participant Email": email,
                            "Status": "Skipped",
                            "Details": "; ".join(dict.fromkeys(errors)),
                            "Certificate ID": "",
                        })
                        continue

                    certificate = DigitalCertificate.objects.create(
                        event=event,
                        participant_name=name,
                        participant_email=email,
                        verification_hash="",
                    )

                    if (
                        not certificate.is_valid
                        or not certificate.verify_integrity()
                    ):
                        raise ValueError(
                            "Certificate integrity validation failed."
                        )

                    pdf_data = _build_bulk_certificate_pdf(
                        certificate,
                        template,
                    )

                    safe_name = "".join(
                        char for char in name
                        if char.isalnum() or char in (" ", "-", "_")
                    ).strip()

                    safe_name = safe_name.replace(" ", "_")[:60] or "Participant"

                    pdf_filename = (
                        f"{safe_name}_{certificate.certificate_id}.pdf"
                    )

                    zip_file.writestr(
                        pdf_filename,
                        pdf_data,
                    )

                    generated_count += 1

                    report_rows.append({
                        "Participant Name": name,
                        "Participant Email": email,
                        "Status": "Generated",
                        "Details": "Certificate generated successfully.",
                        "Certificate ID": str(certificate.certificate_id),
                    })

                # Add the generation report to the ZIP.
                report_buffer = io.StringIO()
                fieldnames = [
                    "Participant Name",
                    "Participant Email",
                    "Status",
                    "Details",
                    "Certificate ID",
                ]

                writer = csv.DictWriter(
                    report_buffer,
                    fieldnames=fieldnames,
                )
                writer.writeheader()
                writer.writerows(report_rows)

                zip_file.writestr(
                    "SatyaChain_Generation_Report.csv",
                    report_buffer.getvalue(),
                )

        if generated_count == 0:
            messages.warning(
                request,
                "No certificates were generated. "
                "Please review the report and correct the participant data."
            )
        else:
            request.session.pop("bulk_upload_preview", None)

        # Return the ZIP even when no certificates were generated.
        # In that case, it contains the CSV report explaining skipped rows.
        zip_buffer.seek(0)

        response = HttpResponse(
            zip_buffer.getvalue(),
            content_type="application/zip",
        )

        response["Content-Disposition"] = (
            'attachment; filename="SatyaChain_Bulk_Certificates.zip"'
        )

        return response

    except Exception:
        messages.error(
            request,
            "Bulk certificate generation failed. "
            "No certificates from this batch were saved. "
            "Please check the participant data and try again."
        )
        return redirect("bulk_certificate_upload")

# ==========================================================
# CERTIFICATE MANAGEMENT
# ==========================================================


@login_required
def manage_certificates(request):
    """
    Display certificates issued by the logged-in Event Organizer.
    Supports searching and filtering by event.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    # Get certificates belonging to this organizer.
    certificates = (
        DigitalCertificate.objects.filter(
            event__organizer=request.user
        )
        .select_related("event")
        .order_by("-issued_at")
    )

    # Count all certificates before applying search/filter.
    total_certificates = certificates.count()

    # Search by participant name, email or certificate ID.
    search_query = request.GET.get("search", "").strip()

    if search_query:
        search_filter = (
            Q(participant_name__icontains=search_query)
            | Q(participant_email__icontains=search_query)
        )

        try:
            certificate_uuid = uuid.UUID(search_query)
            search_filter |= Q(certificate_id=certificate_uuid)
        except (ValueError, TypeError, AttributeError):
            pass

        certificates = certificates.filter(search_filter)

    # Filter certificates by event.
    selected_event = request.GET.get("event", "").strip()

    if selected_event:
        try:
            selected_event_id = int(selected_event)
            certificates = certificates.filter(
                event_id=selected_event_id
            )
        except (ValueError, TypeError):
            selected_event = ""

    # Calculate verification status.
    certificate_rows = []

    for certificate in certificates:
        integrity_ok = certificate.verify_integrity()

        certificate_rows.append({
            "certificate": certificate,
            "integrity_ok": integrity_ok,
            "is_verified": (
                certificate.is_valid and integrity_ok
            ),
        })

    my_events = Event.objects.filter(
        organizer=request.user
    ).order_by("-event_date")

    context = {
        "certificate_rows": certificate_rows,
        "my_events": my_events,
        "search_query": search_query,
        "selected_event": selected_event,
        "total_certificates": total_certificates,
    }

    return render(
        request,
        "accounts/manage_certificates.html",
        context
    )


@login_required
def certificate_details(request, certificate_id):
    """
    Display complete details of an issued certificate.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    certificate = get_object_or_404(
        DigitalCertificate.objects.select_related(
            "event",
            "revoked_by"
        ),
        certificate_id=certificate_id,
        event__organizer=request.user
    )

    integrity_ok = certificate.verify_integrity()

    is_verified = (
        certificate.is_valid and integrity_ok
    )

    context = {
        "certificate": certificate,
        "integrity_ok": integrity_ok,
        "is_verified": is_verified,
    }

    return render(
        request,
        "accounts/certificate_details.html",
        context
    )


@login_required
@require_POST
def revoke_certificate(request, certificate_id):
    """
    Revoke a certificate and record the revocation details.
    """

    if request.user.profile.role != "EVENT_ORGANIZER":
        return redirect("dashboard")

    if request.user.profile.approval_status != "APPROVED":
        messages.error(
            request,
            "Your Event Organizer account is not approved yet."
        )
        return redirect("dashboard")

    certificate = get_object_or_404(
        DigitalCertificate,
        certificate_id=certificate_id,
        event__organizer=request.user
    )

    # Check whether the certificate is already revoked.
    if not certificate.is_valid:
        messages.warning(
            request,
            "This certificate has already been revoked or marked invalid."
        )
        return redirect(
            "certificate_details",
            certificate_id=certificate.certificate_id
        )

    # Get revocation reason from the submitted form.
    reason = request.POST.get(
        "revocation_reason",
        ""
    ).strip()

    if not reason:
        messages.error(
            request,
            "Please provide a reason for revoking this certificate."
        )
        return redirect(
            "certificate_details",
            certificate_id=certificate.certificate_id
        )

    # Save revocation information.
    certificate.is_valid = False
    certificate.revoked_at = timezone.now()
    certificate.revoked_by = request.user
    certificate.revocation_reason = reason

    certificate.save(
        update_fields=[
            "is_valid",
            "revoked_at",
            "revoked_by",
            "revocation_reason",
        ]
    )

    messages.success(
        request,
        "The certificate has been revoked successfully. "
        "Its public verification will now show it as invalid."
    )

    return redirect(
        "certificate_details",
        certificate_id=certificate.certificate_id
    )

# ==========================================================
# SUPER ADMIN USER MANAGEMENT
# ==========================================================


@login_required
def manage_users(request):
    """
    Display and filter registered SatyaChain platform users.
    This first version is read-only; it does not modify accounts.
    """

    # Safely restrict this page to Super Admin users.
    try:
        if request.user.profile.role != "SUPER_ADMIN":
            return redirect("dashboard")
    except UserProfile.DoesNotExist:
        return redirect("home")

    users = (
        UserProfile.objects.select_related("user")
        .order_by("-created_at")
    )

    # Search by username or email address.
    search_query = request.GET.get("search", "").strip()
    if search_query:
        users = users.filter(
            Q(user__username__icontains=search_query)
            | Q(user__email__icontains=search_query)
        )

    # Filter by platform role.
    selected_role = request.GET.get("role", "").strip()
    valid_roles = {value for value, label in UserProfile.ROLE_CHOICES}
    if selected_role in valid_roles:
        users = users.filter(role=selected_role)
    else:
        selected_role = ""

    # Filter by organizer approval status.
    selected_approval = request.GET.get("approval", "").strip()
    valid_approval_statuses = {
        value for value, label in UserProfile.APPROVAL_STATUS_CHOICES
    }
    if selected_approval in valid_approval_statuses:
        users = users.filter(approval_status=selected_approval)
    else:
        selected_approval = ""

    # Filter by active/inactive Django account status.
    selected_account_status = request.GET.get("account_status", "").strip()
    if selected_account_status == "active":
        users = users.filter(user__is_active=True)
    elif selected_account_status == "inactive":
        users = users.filter(user__is_active=False)
    else:
        selected_account_status = ""

    context = {
        "users": users,
        "search_query": search_query,
        "selected_role": selected_role,
        "selected_approval": selected_approval,
        "selected_account_status": selected_account_status,
        "total_users": UserProfile.objects.count(),
    }

    return render(request, "accounts/manage_users.html", context)
