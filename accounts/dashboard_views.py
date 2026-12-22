
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils.dateparse import parse_date
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

from datetime import datetime

import io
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

    return render(
        request,
        "accounts/event_organizer_dashboard.html",
        {
            "my_events": my_events,
            "total_events": my_events.count(),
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

@login_required
def download_certificate(request, certificate_id):
    """
    Generate and download a PDF certificate with a QR code.
    Uses the organizer's saved default certificate template.
    Only the approved Event Organizer who owns the event can download it.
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

    # Check certificate validity and integrity.
    if not certificate.is_valid or not certificate.verify_integrity():
        messages.error(
            request,
            "This certificate is invalid or its integrity check failed."
        )
        return redirect("issue_certificate")

    # Retrieve the organizer's default certificate template.
    template = CertificateTemplate.objects.filter(
        organizer=request.user,
        is_default=True
    ).first()

    # Build public verification URL using the configured public base URL.
    base_url = settings.SATYACHAIN_BASE_URL.rstrip("/")
    verification_path = reverse(
        "verify_certificate",
        args=[certificate.certificate_id]
    )
    verification_url = f"{base_url}{verification_path}"

    # Generate QR code.
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=3,
    )

    qr.add_data(verification_url)
    qr.make(fit=True)

    qr_image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    qr_buffer = io.BytesIO()
    qr_image.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    # Generate PDF in memory.
    pdf_buffer = io.BytesIO()

    page_width, page_height = landscape(A4)

    pdf = canvas.Canvas(
        pdf_buffer,
        pagesize=(page_width, page_height)
    )

    margin = 28

    # --------------------------------------------------
    # BACKGROUND TEMPLATE
    # --------------------------------------------------

    if template and template.background_image:
        try:
            background = ImageReader(
                template.background_image.path
            )

            pdf.drawImage(
                background,
                0,
                0,
                width=page_width,
                height=page_height,
                preserveAspectRatio=False,
                mask="auto",
            )

        except Exception:
            pdf.setLineWidth(3)
            pdf.setStrokeColorRGB(0.08, 0.20, 0.38)

            pdf.rect(
                margin,
                margin,
                page_width - (2 * margin),
                page_height - (2 * margin),
            )

            pdf.setLineWidth(1)
            pdf.setStrokeColorRGB(0.35, 0.55, 0.78)

            pdf.rect(
                margin + 8,
                margin + 8,
                page_width - (2 * (margin + 8)),
                page_height - (2 * (margin + 8)),
            )

    else:
        pdf.setLineWidth(3)
        pdf.setStrokeColorRGB(0.08, 0.20, 0.38)

        pdf.rect(
            margin,
            margin,
            page_width - (2 * margin),
            page_height - (2 * margin),
        )

        pdf.setLineWidth(1)
        pdf.setStrokeColorRGB(0.35, 0.55, 0.78)

        pdf.rect(
            margin + 8,
            margin + 8,
            page_width - (2 * (margin + 8)),
            page_height - (2 * (margin + 8)),
        )

    # --------------------------------------------------
    # TEXT COLOR
    # --------------------------------------------------

    text_color = "#1B2A4A"

    if template and template.text_color:
        text_color = template.text_color

    try:
        text_color = text_color.lstrip("#")

        red = int(text_color[0:2], 16) / 255
        green = int(text_color[2:4], 16) / 255
        blue = int(text_color[4:6], 16) / 255

    except (ValueError, IndexError):
        red = 0.08
        green = 0.20
        blue = 0.38

    # --------------------------------------------------
    # LOGO
    # --------------------------------------------------

    if template and template.logo_image:
        try:
            logo = ImageReader(
                template.logo_image.path
            )

            pdf.drawImage(
                logo,
                page_width / 2 - 35,
                page_height - 95,
                width=70,
                height=50,
                preserveAspectRatio=True,
                mask="auto",
                anchor="c",
            )

        except Exception:
            pass

    # --------------------------------------------------
    # CERTIFICATE HEADING
    # --------------------------------------------------

    certificate_heading = "CERTIFICATE OF ACHIEVEMENT"

    if template and template.certificate_heading:
        certificate_heading = template.certificate_heading

    pdf.setFillColorRGB(red, green, blue)
    pdf.setFont("Helvetica-Bold", 28)

    pdf.drawCentredString(
        page_width / 2,
        page_height - 115,
        certificate_heading,
    )

    # --------------------------------------------------
    # INTRODUCTORY TEXT
    # --------------------------------------------------

    pdf.setFillColorRGB(0.25, 0.25, 0.25)
    pdf.setFont("Helvetica", 14)

    pdf.drawCentredString(
        page_width / 2,
        page_height - 150,
        "This certificate is proudly presented to",
    )

    # --------------------------------------------------
    # PARTICIPANT NAME
    # --------------------------------------------------

    pdf.setFillColorRGB(red, green, blue)
    pdf.setFont("Helvetica-Bold", 26)

    pdf.drawCentredString(
        page_width / 2,
        page_height - 195,
        certificate.participant_name,
    )

    # --------------------------------------------------
    # EVENT DESCRIPTION
    # --------------------------------------------------

    pdf.setFillColorRGB(0.25, 0.25, 0.25)
    pdf.setFont("Helvetica", 13)

    pdf.drawCentredString(
        page_width / 2,
        page_height - 230,
        "For successfully participating in",
    )

    # --------------------------------------------------
    # EVENT NAME
    # --------------------------------------------------

    pdf.setFillColorRGB(red, green, blue)
    pdf.setFont("Helvetica-Bold", 18)

    pdf.drawCentredString(
        page_width / 2,
        page_height - 260,
        certificate.event.event_name,
    )

    # --------------------------------------------------
    # EVENT DETAILS
    # --------------------------------------------------

    pdf.setFillColorRGB(0.25, 0.25, 0.25)
    pdf.setFont("Helvetica", 12)

    pdf.drawCentredString(
        page_width / 2,
        page_height - 285,
        f"Event Date: {certificate.event.event_date}",
    )

    pdf.drawCentredString(
        page_width / 2,
        page_height - 305,
        f"Venue: {certificate.event.venue}",
    )

    # --------------------------------------------------
    # QR CODE AND VERIFICATION DETAILS
    # --------------------------------------------------

    qr_size = 62
    qr_position = "BOTTOM_RIGHT"

    if template and template.qr_position:
        qr_position = template.qr_position

    qr_y = margin + 50

    if qr_position == "BOTTOM_LEFT":
        qr_x = margin + 30
        details_x = qr_x + qr_size + 18

        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColorRGB(red, green, blue)
        pdf.drawString(
            details_x,
            qr_y + 38,
            "CERTIFICATE VERIFICATION DETAILS",
        )

        pdf.setFont("Helvetica", 7)
        pdf.setFillColorRGB(0.25, 0.25, 0.25)
        pdf.drawString(
            details_x,
            qr_y + 22,
            f"Certificate ID: {certificate.certificate_id}",
        )
        pdf.drawString(
            details_x,
            qr_y + 8,
            f"Verification Hash: {certificate.verification_hash}",
        )

    else:
        qr_x = page_width - margin - qr_size - 30
        details_x = qr_x - 18

        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColorRGB(red, green, blue)
        pdf.drawRightString(
            details_x,
            qr_y + 38,
            "CERTIFICATE VERIFICATION DETAILS",
        )

        pdf.setFont("Helvetica", 7)
        pdf.setFillColorRGB(0.25, 0.25, 0.25)
        pdf.drawRightString(
            details_x,
            qr_y + 22,
            f"Certificate ID: {certificate.certificate_id}",
        )
        pdf.drawRightString(
            details_x,
            qr_y + 8,
            f"Verification Hash: {certificate.verification_hash}",
        )

    # Draw QR code.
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
    pdf.setFillColorRGB(red, green, blue)
    pdf.drawCentredString(
        qr_x + qr_size / 2,
        qr_y - 12,
        "SCAN TO VERIFY",
    )

    # --------------------------------------------------
    # FINISH PDF
    # --------------------------------------------------

    pdf.showPage()
    pdf.save()

    pdf_buffer.seek(0)

    response = HttpResponse(
        pdf_buffer.getvalue(),
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        f'attachment; filename="SatyaChain_Certificate_'
        f'{certificate.certificate_id}.pdf"'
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
def certificate_design_studio(request):
    """
    Certificate Design Studio for approved Event Organizers.
    Allows organizers to upload and save reusable certificate templates.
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
        template_name = request.POST.get("template_name", "").strip()
        certificate_heading = request.POST.get(
            "certificate_heading", "CERTIFICATE OF ACHIEVEMENT"
        ).strip()
        design_style = request.POST.get("design_style", "MODERN")
        text_color = request.POST.get("text_color", "#1B2A4A").strip()
        qr_position = request.POST.get("qr_position", "BOTTOM_RIGHT")
        background_image = request.FILES.get("background_image")
        logo_image = request.FILES.get("logo_image")
        is_default = request.POST.get("is_default") == "on"

        # Validate required fields and supported choices.
        valid_design_styles = {
            choice[0]
            for choice in CertificateTemplate.DESIGN_STYLE_CHOICES
        }

        valid_qr_positions = {
            choice[0]
            for choice in CertificateTemplate.QR_POSITION_CHOICES
        }

        if not template_name or not certificate_heading:
            messages.error(
                request,
                "Please enter the template name and certificate heading."
            )

        elif not background_image:
            messages.error(
                request,
                "Please upload a certificate background image."
            )

        elif design_style not in valid_design_styles:
            messages.error(
                request,
                "Please select a valid certificate design style."
            )

        elif qr_position not in valid_qr_positions:
            messages.error(
                request,
                "Please select a valid QR code position."
            )

        elif (
            len(text_color) != 7
            or not text_color.startswith("#")
            or any(
                char not in "0123456789abcdefABCDEF"
                for char in text_color[1:]
            )
        ):
            messages.error(
                request,
                "Please select a valid hexadecimal text color."
            )

        else:
            # Ensure an organizer can have only one default template at a time.
            if is_default:
                CertificateTemplate.objects.filter(
                    organizer=request.user,
                    is_default=True
                ).update(is_default=False)

            CertificateTemplate.objects.create(
                organizer=request.user,
                template_name=template_name,
                background_image=background_image,
                logo_image=logo_image,
                design_style=design_style,
                certificate_heading=certificate_heading,
                text_color=text_color,
                qr_position=qr_position,
                is_default=is_default,
            )

            messages.success(
                request,
                f"Certificate template '{template_name}' saved successfully!"
            )

            return redirect("certificate_design_studio")

    my_templates = CertificateTemplate.objects.filter(
        organizer=request.user
    ).order_by("-created_at")

    return render(
        request,
        "accounts/certificate_design_studio.html",
        {"my_templates": my_templates}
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
    """
    Create one certificate PDF in memory for bulk generation.
    Uses the organizer's saved default certificate design.
    """

    base_url = settings.SATYACHAIN_BASE_URL.rstrip("/")
    verification_path = reverse(
        "verify_certificate",
        args=[certificate.certificate_id]
    )
    verification_url = f"{base_url}{verification_path}"

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=3,
    )
    qr.add_data(verification_url)
    qr.make(fit=True)

    qr_image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    qr_buffer = io.BytesIO()
    qr_image.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    pdf_buffer = io.BytesIO()
    page_width, page_height = landscape(A4)

    pdf = canvas.Canvas(
        pdf_buffer,
        pagesize=(page_width, page_height)
    )

    margin = 28

    # Background or standard border.
    if template and template.background_image:
        try:
            background = ImageReader(
                template.background_image.path
            )
            pdf.drawImage(
                background,
                0,
                0,
                width=page_width,
                height=page_height,
                preserveAspectRatio=False,
                mask="auto",
            )
        except Exception:
            pdf.setLineWidth(3)
            pdf.setStrokeColorRGB(0.08, 0.20, 0.38)
            pdf.rect(
                margin,
                margin,
                page_width - (2 * margin),
                page_height - (2 * margin),
            )
    else:
        pdf.setLineWidth(3)
        pdf.setStrokeColorRGB(0.08, 0.20, 0.38)
        pdf.rect(
            margin,
            margin,
            page_width - (2 * margin),
            page_height - (2 * margin),
        )

    # Text color.
    text_color = (
        template.text_color
        if template and template.text_color
        else "#1B2A4A"
    )

    try:
        text_color = text_color.lstrip("#")
        red = int(text_color[0:2], 16) / 255
        green = int(text_color[2:4], 16) / 255
        blue = int(text_color[4:6], 16) / 255
    except (ValueError, IndexError):
        red, green, blue = 0.08, 0.20, 0.38

    # Optional logo.
    if template and template.logo_image:
        try:
            logo = ImageReader(template.logo_image.path)
            pdf.drawImage(
                logo,
                page_width / 2 - 35,
                page_height - 95,
                width=70,
                height=50,
                preserveAspectRatio=True,
                mask="auto",
                anchor="c",
            )
        except Exception:
            pass

    heading = (
        template.certificate_heading
        if template and template.certificate_heading
        else "CERTIFICATE OF ACHIEVEMENT"
    )

    pdf.setFillColorRGB(red, green, blue)
    pdf.setFont("Helvetica-Bold", 28)
    pdf.drawCentredString(
        page_width / 2,
        page_height - 115,
        heading,
    )

    pdf.setFillColorRGB(0.25, 0.25, 0.25)
    pdf.setFont("Helvetica", 14)
    pdf.drawCentredString(
        page_width / 2,
        page_height - 150,
        "This certificate is proudly presented to",
    )

    pdf.setFillColorRGB(red, green, blue)
    pdf.setFont("Helvetica-Bold", 26)
    pdf.drawCentredString(
        page_width / 2,
        page_height - 195,
        certificate.participant_name[:80],
    )

    pdf.setFillColorRGB(0.25, 0.25, 0.25)
    pdf.setFont("Helvetica", 13)
    pdf.drawCentredString(
        page_width / 2,
        page_height - 230,
        "For successfully participating in",
    )

    pdf.setFillColorRGB(red, green, blue)
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawCentredString(
        page_width / 2,
        page_height - 260,
        certificate.event.event_name[:80],
    )

    pdf.setFillColorRGB(0.25, 0.25, 0.25)
    pdf.setFont("Helvetica", 12)
    pdf.drawCentredString(
        page_width / 2,
        page_height - 285,
        f"Event Date: {certificate.event.event_date}",
    )
    pdf.drawCentredString(
        page_width / 2,
        page_height - 305,
        f"Venue: {certificate.event.venue[:100]}",
    )

    # QR code and verification details.
    qr_size = 62
    qr_position = (
        template.qr_position
        if template and template.qr_position
        else "BOTTOM_RIGHT"
    )
    qr_y = margin + 50

    if qr_position == "BOTTOM_LEFT":
        qr_x = margin + 30
        details_x = qr_x + qr_size + 18

        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColorRGB(red, green, blue)
        pdf.drawString(
            details_x,
            qr_y + 38,
            "CERTIFICATE VERIFICATION DETAILS",
        )

        pdf.setFont("Helvetica", 7)
        pdf.setFillColorRGB(0.25, 0.25, 0.25)
        pdf.drawString(
            details_x,
            qr_y + 22,
            f"Certificate ID: {certificate.certificate_id}",
        )
        pdf.drawString(
            details_x,
            qr_y + 8,
            f"Verification Hash: {certificate.verification_hash}",
        )
    else:
        qr_x = page_width - margin - qr_size - 30
        details_x = qr_x - 18

        pdf.setFont("Helvetica-Bold", 8)
        pdf.setFillColorRGB(red, green, blue)
        pdf.drawRightString(
            details_x,
            qr_y + 38,
            "CERTIFICATE VERIFICATION DETAILS",
        )

        pdf.setFont("Helvetica", 7)
        pdf.setFillColorRGB(0.25, 0.25, 0.25)
        pdf.drawRightString(
            details_x,
            qr_y + 22,
            f"Certificate ID: {certificate.certificate_id}",
        )
        pdf.drawRightString(
            details_x,
            qr_y + 8,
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
    pdf.setFillColorRGB(red, green, blue)
    pdf.drawCentredString(
        qr_x + qr_size / 2,
        qr_y - 12,
        "SCAN TO VERIFY",
    )

    pdf.showPage()
    pdf.save()
    pdf_buffer.seek(0)

    return pdf_buffer.getvalue()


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
            return redirect("bulk_certificate_upload")

        request.session.pop("bulk_upload_preview", None)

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
