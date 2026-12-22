
from django.urls import path
from . import views
from . import dashboard_views


urlpatterns = [
    # Login and Logout
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Registration
    path("register/", views.register_view, name="register"),

    # Main Dashboard
    path(
        "dashboard/",
        dashboard_views.dashboard_view,
        name="dashboard",
    ),

    # Role-Based Dashboards
    path(
        "dashboard/super-admin/",
        dashboard_views.super_admin_dashboard,
        name="super_admin_dashboard",
    ),

    path(
        "dashboard/event-organizer/",
        dashboard_views.event_organizer_dashboard,
        name="event_organizer_dashboard",
    ),

    path(
        "dashboard/public-verifier/",
        dashboard_views.public_verifier_dashboard,
        name="public_verifier_dashboard",
    ),

    # Super Admin - User Management
    path(
        "dashboard/super-admin/manage-users/",
        dashboard_views.manage_users,
        name="manage_users",
    ),

    # Super Admin - Organizer Review Details
    path(
        "dashboard/super-admin/organizer/<int:profile_id>/details/",
        dashboard_views.organizer_review_details,
        name="organizer_review_details",
    ),

    # Event Organizer Approval
    path(
        "dashboard/super-admin/approve-organizer/<int:profile_id>/",
        dashboard_views.approve_organizer,
        name="approve_organizer",
    ),

    path(
        "dashboard/super-admin/reject-organizer/<int:profile_id>/",
        dashboard_views.reject_organizer,
        name="reject_organizer",
    ),

    # Event Organizer - Manage Participants
    path(
        "dashboard/event-organizer/participants/",
        dashboard_views.organizer_participants,
        name="organizer_participants",
    ),

    # Event Organizer - QR Verification
    path(
        "dashboard/event-organizer/verification/",
        dashboard_views.organizer_verification,
        name="organizer_verification",
    ),

    # Event Organizer - Create Event
    path(
        "dashboard/event-organizer/create-event/",
        dashboard_views.create_event,
        name="create_event",
    ),

    # Event Organizer - Edit Event
    path(
        "dashboard/event-organizer/edit-event/<int:event_id>/",
        dashboard_views.edit_event,
        name="edit_event",
    ),

    # Event Organizer - Delete Event
    path(
        "dashboard/event-organizer/delete-event/<int:event_id>/",
        dashboard_views.delete_event,
        name="delete_event",
    ),

    # Event Organizer - Certificate Design Studio
    path(
        "dashboard/event-organizer/certificate-design-studio/",
        dashboard_views.certificate_design_studio,
        name="certificate_design_studio",
    ),

    # Event Organizer - Download Bulk Excel Template
    path(
        "dashboard/event-organizer/download-bulk-template/",
        dashboard_views.download_bulk_excel_template,
        name="download_bulk_excel_template",
    ),

    # Event Organizer - Upload Participant Excel
    path(
        "dashboard/event-organizer/bulk-upload/",
        dashboard_views.bulk_certificate_upload,
        name="bulk_certificate_upload",
    ),

    # Event Organizer - Generate Bulk Certificates and Download ZIP
    path(
        "dashboard/event-organizer/bulk-generate/",
        dashboard_views.bulk_certificate_generate,
        name="bulk_certificate_generate",
    ),

    # Event Organizer - Issue Digital Certificate
    path(
        "dashboard/event-organizer/issue-certificate/",
        dashboard_views.issue_certificate,
        name="issue_certificate",
    ),

    # Event Organizer - Download PDF Certificate
    path(
        "dashboard/event-organizer/certificate/<uuid:certificate_id>/download/",
        dashboard_views.download_certificate,
        name="download_certificate",
    ),

    # ======================================================
    # CERTIFICATE MANAGEMENT
    # ======================================================

    # View and Manage All Issued Certificates
    path(
        "dashboard/event-organizer/manage-certificates/",
        dashboard_views.manage_certificates,
        name="manage_certificates",
    ),

    # View Individual Certificate Details
    path(
        "dashboard/event-organizer/certificate/<uuid:certificate_id>/details/",
        dashboard_views.certificate_details,
        name="certificate_details",
    ),

    # Revoke Individual Certificate
    path(
        "dashboard/event-organizer/certificate/<uuid:certificate_id>/revoke/",
        dashboard_views.revoke_certificate,
        name="revoke_certificate",
    ),

    # Public - Verify Digital Certificate using QR Code
    path(
        "verify-certificate/<uuid:certificate_id>/",
        dashboard_views.verify_certificate,
        name="verify_certificate",
    ),
]
