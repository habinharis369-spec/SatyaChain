from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

import zipfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from .models import (
    UserProfile,
    Event,
    DigitalCertificate,
    CertificateTemplate,
    OrganizerApprovalLog,
)


class RegistrationAndLoginTests(TestCase):
    def test_registration_creates_pending_organizer(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "neworganizer",
                "email": "NEWORGANIZER@example.com",
                "password": "V3ry-Strong-Unique-Passphrase-2026!",
                "confirm_password": "V3ry-Strong-Unique-Passphrase-2026!",
            },
        )
        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(username="neworganizer")
        self.assertEqual(user.email, "neworganizer@example.com")
        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.role, "EVENT_ORGANIZER")
        self.assertEqual(profile.approval_status, "PENDING")

    def test_registration_rejects_password_mismatch(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "mismatchuser",
                "email": "mismatch@example.com",
                "password": "V3ry-Strong-Unique-Passphrase-2026!",
                "confirm_password": "Different-Password-2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="mismatchuser").exists())

    def test_registration_rejects_duplicate_username(self):
        User.objects.create_user(
            username="existinguser",
            email="existing@example.com",
            password="Existing-Strong-Password-2026!",
        )
        response = self.client.post(
            reverse("register"),
            {
                "username": "existinguser",
                "email": "another@example.com",
                "password": "V3ry-Strong-Unique-Passphrase-2026!",
                "confirm_password": "V3ry-Strong-Unique-Passphrase-2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(username="existinguser").count(), 1)

    def test_pending_organizer_cannot_log_in(self):
        user = User.objects.create_user(
            username="pendingorganizer",
            password="Pending-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=user, role="EVENT_ORGANIZER", approval_status="PENDING"
        )
        response = self.client.post(
            reverse("login"),
            {
                "username": "pendingorganizer",
                "password": "Pending-Strong-Password-2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "awaiting Super Admin approval")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_rejected_organizer_cannot_log_in(self):
        user = User.objects.create_user(
            username="rejectedorganizer",
            password="Rejected-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=user, role="EVENT_ORGANIZER", approval_status="REJECTED"
        )
        response = self.client.post(
            reverse("login"),
            {
                "username": "rejectedorganizer",
                "password": "Rejected-Strong-Password-2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "registration has been rejected")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_approved_organizer_can_log_in(self):
        user = User.objects.create_user(
            username="approvedorganizer",
            password="Approved-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=user, role="EVENT_ORGANIZER", approval_status="APPROVED"
        )
        response = self.client.post(
            reverse("login"),
            {
                "username": "approvedorganizer",
                "password": "Approved-Strong-Password-2026!",
            },
        )
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertIn("_auth_user_id", self.client.session)


class OrganizerApprovalTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="superadmin",
            password="SuperAdmin-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.admin, role="SUPER_ADMIN", approval_status="APPROVED"
        )
        self.organizer = User.objects.create_user(
            username="organizer_to_review",
            password="Organizer-Strong-Password-2026!",
        )
        self.organizer_profile = UserProfile.objects.create(
            user=self.organizer,
            role="EVENT_ORGANIZER",
            approval_status="PENDING",
        )

    def test_super_admin_can_approve_pending_organizer_and_audit_it(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("approve_organizer", args=[self.organizer_profile.pk])
        )
        self.assertRedirects(response, reverse("super_admin_dashboard"))
        self.organizer_profile.refresh_from_db()
        self.assertEqual(self.organizer_profile.approval_status, "APPROVED")
        log = OrganizerApprovalLog.objects.get(
            organizer=self.organizer_profile, decision="APPROVED"
        )
        self.assertEqual(log.reviewed_by, self.admin)
        self.assertEqual(log.organizer_username, self.organizer.username)

    def test_non_admin_cannot_approve_organizer(self):
        ordinary_user = User.objects.create_user(
            username="ordinaryuser",
            password="Ordinary-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=ordinary_user,
            role="EVENT_ORGANIZER",
            approval_status="APPROVED",
        )
        self.client.force_login(ordinary_user)
        response = self.client.post(
            reverse("approve_organizer", args=[self.organizer_profile.pk])
        )
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.organizer_profile.refresh_from_db()
        self.assertEqual(self.organizer_profile.approval_status, "PENDING")
        self.assertFalse(OrganizerApprovalLog.objects.exists())

    def test_approval_endpoint_rejects_get_requests(self):
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("approve_organizer", args=[self.organizer_profile.pk])
        )
        self.assertEqual(response.status_code, 405)
        self.organizer_profile.refresh_from_db()
        self.assertEqual(self.organizer_profile.approval_status, "PENDING")

    def test_super_admin_can_reject_with_reason_and_audit_it(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("reject_organizer", args=[self.organizer_profile.pk]),
            {"reason": "Incomplete organization details"},
        )
        self.assertRedirects(response, reverse("super_admin_dashboard"))
        self.organizer_profile.refresh_from_db()
        self.assertEqual(self.organizer_profile.approval_status, "REJECTED")
        log = OrganizerApprovalLog.objects.get(
            organizer=self.organizer_profile, decision="REJECTED"
        )
        self.assertEqual(log.reason, "Incomplete organization details")
        self.assertEqual(log.reviewed_by, self.admin)

    def test_rejection_requires_a_reason(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("reject_organizer", args=[self.organizer_profile.pk]),
            {"reason": "   "},
        )
        self.assertRedirects(response, reverse("super_admin_dashboard"))
        self.organizer_profile.refresh_from_db()
        self.assertEqual(self.organizer_profile.approval_status, "PENDING")
        self.assertFalse(OrganizerApprovalLog.objects.exists())


class CertificateIntegrityTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username="certificateorganizer",
            password="Certificate-Strong-Password-2026!",
        )
        self.event = Event.objects.create(
            organizer=self.organizer,
            event_name="SatyaChain Test Workshop",
            description="Automated test event",
            event_date="2026-12-23",
            venue="Test Venue",
        )

    def test_certificate_receives_unique_id_and_verification_hash(self):
        certificate = DigitalCertificate.objects.create(
            event=self.event,
            participant_name="Test Participant",
            participant_email="participant@example.com",
        )
        self.assertIsNotNone(certificate.certificate_id)
        self.assertEqual(len(certificate.verification_hash), 64)
        self.assertTrue(certificate.verify_integrity())

    def test_certificate_integrity_fails_after_protected_data_changes(self):
        certificate = DigitalCertificate.objects.create(
            event=self.event,
            participant_name="Original Participant",
            participant_email="participant@example.com",
        )
        certificate.participant_name = "Changed Participant"
        self.assertFalse(certificate.verify_integrity())


class EventManagementTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username="eventorganizer",
            password="Event-Organizer-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.organizer,
            role="EVENT_ORGANIZER",
            approval_status="APPROVED",
        )

        self.other_organizer = User.objects.create_user(
            username="otherorganizer",
            password="Other-Organizer-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.other_organizer,
            role="EVENT_ORGANIZER",
            approval_status="APPROVED",
        )

        self.admin = User.objects.create_user(
            username="eventadmin",
            password="Event-Admin-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.admin,
            role="SUPER_ADMIN",
            approval_status="APPROVED",
        )

        self.event = Event.objects.create(
            organizer=self.organizer,
            event_name="Original Workshop",
            description="Original description",
            event_date="2026-12-23",
            venue="Original venue",
        )

    def valid_event_data(self, **overrides):
        data = {
            "event_name": "New SatyaChain Workshop",
            "description": "A workshop for automated testing",
            "event_date": "2027-01-15",
            "venue": "MG University",
        }
        data.update(overrides)
        return data

    def test_approved_organizer_can_create_event(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            reverse("create_event"),
            self.valid_event_data(),
        )
        self.assertRedirects(
            response,
            reverse("event_organizer_dashboard"),
            fetch_redirect_response=False,
        )
        created_event = Event.objects.get(event_name="New SatyaChain Workshop")
        self.assertEqual(created_event.organizer, self.organizer)
        self.assertEqual(Event.objects.filter(organizer=self.organizer).count(), 2)

    def test_create_event_rejects_missing_required_fields(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            reverse("create_event"),
            self.valid_event_data(event_name=""),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fill in all fields")
        self.assertEqual(Event.objects.filter(organizer=self.organizer).count(), 1)

    def test_create_event_rejects_invalid_date(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            reverse("create_event"),
            self.valid_event_data(event_date="not-a-date"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fill in all fields")
        self.assertEqual(Event.objects.filter(organizer=self.organizer).count(), 1)

    def test_unapproved_organizer_cannot_create_event(self):
        pending_user = User.objects.create_user(
            username="pendingeventorganizer",
            password="Pending-Event-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=pending_user,
            role="EVENT_ORGANIZER",
            approval_status="PENDING",
        )
        self.client.force_login(pending_user)
        response = self.client.post(
            reverse("create_event"),
            self.valid_event_data(),
        )
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertFalse(
            Event.objects.filter(event_name="New SatyaChain Workshop").exists()
        )

    def test_non_organizer_cannot_create_event(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("create_event"),
            self.valid_event_data(),
        )
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertFalse(
            Event.objects.filter(event_name="New SatyaChain Workshop").exists()
        )

    def test_organizer_can_edit_own_event(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            reverse("edit_event", args=[self.event.pk]),
            self.valid_event_data(event_name="Updated Workshop"),
        )
        self.assertRedirects(
            response,
            reverse("event_organizer_dashboard"),
            fetch_redirect_response=False,
        )
        self.event.refresh_from_db()
        self.assertEqual(self.event.event_name, "Updated Workshop")
        self.assertEqual(self.event.description, "A workshop for automated testing")
        self.assertEqual(str(self.event.event_date), "2027-01-15")
        self.assertEqual(self.event.venue, "MG University")

    def test_unapproved_organizer_cannot_edit_event(self):
        pending_user = User.objects.create_user(
            username="pendingediteventorganizer",
            password="Pending-Edit-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=pending_user,
            role="EVENT_ORGANIZER",
            approval_status="PENDING",
        )

        self.client.force_login(pending_user)

        response = self.client.post(
            reverse("edit_event", args=[self.event.pk]),
            self.valid_event_data(event_name="Unauthorized Update"),
        )

        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )

        self.event.refresh_from_db()
        self.assertEqual(self.event.event_name, "Original Workshop")
        self.assertEqual(self.event.description, "Original description")
        self.assertEqual(str(self.event.event_date), "2026-12-23")
        self.assertEqual(self.event.venue, "Original venue")

    def test_edit_event_rejects_invalid_data_without_changing_event(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            reverse("edit_event", args=[self.event.pk]),
            self.valid_event_data(event_name=""),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fill in all fields")
        self.event.refresh_from_db()
        self.assertEqual(self.event.event_name, "Original Workshop")

    def test_edit_event_rejects_invalid_date_without_changing_event(self):
        self.client.force_login(self.organizer)
        response = self.client.post(
            reverse("edit_event", args=[self.event.pk]),
            self.valid_event_data(
                event_name="Updated Workshop",
                event_date="not-a-date",
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fill in all fields")

        self.event.refresh_from_db()
        self.assertEqual(self.event.event_name, "Original Workshop")
        self.assertEqual(self.event.description, "Original description")
        self.assertEqual(str(self.event.event_date), "2026-12-23")
        self.assertEqual(self.event.venue, "Original venue")

    def test_organizer_cannot_edit_another_organizers_event(self):
        self.client.force_login(self.other_organizer)
        response = self.client.get(reverse("edit_event", args=[self.event.pk]))
        self.assertEqual(response.status_code, 404)
        self.event.refresh_from_db()
        self.assertEqual(self.event.event_name, "Original Workshop")

    def test_organizer_can_delete_own_event_using_post(self):
        self.client.force_login(self.organizer)
        response = self.client.post(reverse("delete_event", args=[self.event.pk]))
        self.assertRedirects(
            response,
            reverse("event_organizer_dashboard"),
            fetch_redirect_response=False,
        )
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_delete_event_rejects_get_requests(self):
        self.client.force_login(self.organizer)
        response = self.client.get(reverse("delete_event", args=[self.event.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_organizer_cannot_delete_another_organizers_event(self):
        self.client.force_login(self.other_organizer)
        response = self.client.post(reverse("delete_event", args=[self.event.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_non_organizer_cannot_delete_event(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("delete_event", args=[self.event.pk]))
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())


class BulkCertificateGenerationTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username="bulkorganizer",
            password="Bulk-Organizer-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.organizer,
            role="EVENT_ORGANIZER",
            approval_status="APPROVED",
        )

        self.other_organizer = User.objects.create_user(
            username="otherbulkorganizer",
            password="Other-Bulk-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.other_organizer,
            role="EVENT_ORGANIZER",
            approval_status="APPROVED",
        )

        self.pending_organizer = User.objects.create_user(
            username="pendingbulkorganizer",
            password="Pending-Bulk-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.pending_organizer,
            role="EVENT_ORGANIZER",
            approval_status="PENDING",
        )

        self.event = Event.objects.create(
            organizer=self.organizer,
            event_name="Bulk Generation Test Workshop",
            description="Testing bulk certificate generation",
            event_date="2027-01-15",
            venue="MG University",
        )
        self.other_event = Event.objects.create(
            organizer=self.other_organizer,
            event_name="Another Organizer Workshop",
            description="An event owned by another organizer",
            event_date="2027-01-16",
            venue="Another Venue",
        )

    def make_excel_upload(self, rows, filename="participants.xlsx"):
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(["Participant Name", "Participant Email"])
        for row in rows:
            worksheet.append(row)

        file_buffer = BytesIO()
        workbook.save(file_buffer)
        workbook.close()
        file_buffer.seek(0)

        return SimpleUploadedFile(
            filename,
            file_buffer.read(),
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

    def upload_participants(self, rows, event=None):
        self.client.force_login(self.organizer)
        uploaded_file = self.make_excel_upload(rows)
        return self.client.post(
            reverse("bulk_certificate_upload"),
            {
                "event_id": (event or self.event).pk,
                "participant_file": uploaded_file,
            },
        )

    def test_bulk_upload_page_requires_login(self):
        response = self.client.get(reverse("bulk_certificate_upload"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_approved_organizer_can_open_bulk_upload_page(self):
        self.client.force_login(self.organizer)
        response = self.client.get(reverse("bulk_certificate_upload"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/bulk_certificate_upload.html")

    def test_pending_organizer_cannot_open_bulk_upload_page(self):
        self.client.force_login(self.pending_organizer)
        response = self.client.get(reverse("bulk_certificate_upload"))
        self.assertEqual(response.status_code, 302)

    def test_upload_rejects_event_owned_by_another_organizer(self):
        response = self.upload_participants(
            [("Participant One", "one@example.com")],
            event=self.other_event,
        )
        # The view deliberately returns 404 to avoid revealing another
        # organizer's event to the current organizer.
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("bulk_upload_preview", self.client.session)
        self.assertFalse(DigitalCertificate.objects.exists())

    def test_valid_excel_upload_displays_preview_and_saves_session_data(self):
        response = self.upload_participants(
            [
                ("Participant One", "one@example.com"),
                ("Participant Two", "two@example.com"),
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/bulk_certificate_preview.html")
        self.assertContains(response, "Participant One")
        self.assertContains(response, "Participant Two")

        preview = self.client.session.get("bulk_upload_preview")
        self.assertIsNotNone(preview)
        self.assertEqual(preview["event_id"], self.event.pk)
        self.assertEqual(preview["organizer_id"], self.organizer.pk)
        self.assertEqual(len(preview["rows"]), 2)

    def test_upload_rejects_file_that_is_not_xlsx(self):
        self.client.force_login(self.organizer)
        uploaded_file = SimpleUploadedFile(
            "participants.csv",
            b"Participant Name,Participant Email\\nParticipant,person@example.com",
            content_type="text/csv",
        )
        response = self.client.post(
            reverse("bulk_certificate_upload"),
            {
                "event_id": self.event.pk,
                "participant_file": uploaded_file,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(DigitalCertificate.objects.exists())

    def test_generate_endpoint_rejects_get_requests(self):
        self.client.force_login(self.organizer)
        response = self.client.get(reverse("bulk_certificate_generate"))
        self.assertEqual(response.status_code, 405)

    def test_valid_participants_generate_certificates_and_downloadable_zip(self):
        upload_response = self.upload_participants(
            [
                ("Participant One", "one@example.com"),
                ("Participant Two", "two@example.com"),
            ]
        )
        self.assertEqual(upload_response.status_code, 200)

        response = self.client.post(reverse("bulk_certificate_generate"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertIn("SatyaChain_Bulk_Certificates.zip", response["Content-Disposition"])
        self.assertEqual(
            DigitalCertificate.objects.filter(event=self.event).count(),
            2,
        )

        with zipfile.ZipFile(BytesIO(response.content)) as archive:
            archive_names = archive.namelist()
            pdf_files = [name for name in archive_names if name.lower().endswith(".pdf")]
            report_files = [
                name for name in archive_names
                if name == "SatyaChain_Generation_Report.csv"
            ]
            self.assertEqual(len(pdf_files), 2)
            self.assertEqual(len(report_files), 1)
            report_content = archive.read(report_files[0]).decode("utf-8-sig")
            self.assertIn("Participant One", report_content)
            self.assertIn("Participant Two", report_content)

        self.assertNotIn("bulk_upload_preview", self.client.session)

    def test_zero_valid_participants_still_receive_generation_report_zip(self):
        upload_response = self.upload_participants(
            [("Invalid Email Participant", "not-an-email")]
        )
        self.assertEqual(upload_response.status_code, 200)

        response = self.client.post(reverse("bulk_certificate_generate"))

        # Even when every row is skipped, the organizer must receive the CSV
        # report explaining why no certificate was generated.
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        with zipfile.ZipFile(BytesIO(response.content)) as archive:
            self.assertEqual(
                archive.namelist(),
                ["SatyaChain_Generation_Report.csv"],
            )
            report_content = archive.read(
                "SatyaChain_Generation_Report.csv"
            ).decode("utf-8-sig")
            self.assertIn("Invalid Email Participant", report_content)
            self.assertIn("Skipped", report_content)

        self.assertEqual(DigitalCertificate.objects.count(), 0)
        # Keep the preview available so the organizer can correct and retry.
        self.assertIn("bulk_upload_preview", self.client.session)

    def test_another_organizer_cannot_generate_from_session_preview(self):
        self.upload_participants(
            [("Participant One", "one@example.com")]
        )
        self.client.force_login(self.other_organizer)

        response = self.client.post(reverse("bulk_certificate_generate"))

        self.assertEqual(response.status_code, 302)
        self.assertFalse(DigitalCertificate.objects.exists())


class CertificateDesignStudioTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            username="designstudioorganizer",
            password="Design-Studio-Strong-Password-2026!",
        )
        UserProfile.objects.create(
            user=self.organizer,
            role="EVENT_ORGANIZER",
            approval_status="APPROVED",
        )
        self.template = CertificateTemplate.objects.create(
            organizer=self.organizer,
            template_name="Existing Test Template",
            background_image="certificate_templates/backgrounds/existing.png",
            logo_image="certificate_templates/logos/existing-logo.png",
            signature_image="certificate_templates/signatures/existing-signature.png",
            signature_mode="IMAGE",
            layout_config={},
        )
        self.client.force_login(self.organizer)

    def edit_template(self, **overrides):
        data = {
            "action": "save_template",
            "template_id": str(self.template.pk),
            "template_name": "Existing Test Template Updated",
            "certificate_heading": "CERTIFICATE OF ACHIEVEMENT",
            "design_style": "MODERN",
            "text_color": "#1B2A4A",
            "qr_position": "BOTTOM_RIGHT",
            "signature_mode": "NONE",
            "layout_config": "{}",
        }
        data.update(overrides)
        return self.client.post(reverse("certificate_design_studio"), data)

    def test_edit_can_remove_existing_logo(self):
        response = self.edit_template(remove_logo="on")

        self.assertRedirects(
            response,
            reverse("certificate_design_studio"),
            fetch_redirect_response=False,
        )
        self.template.refresh_from_db()
        self.assertFalse(bool(self.template.logo_image))
        self.assertTrue(bool(self.template.signature_image))

    def test_edit_can_remove_existing_signature_image(self):
        response = self.edit_template(remove_signature="on")

        self.assertRedirects(
            response,
            reverse("certificate_design_studio"),
            fetch_redirect_response=False,
        )
        self.template.refresh_from_db()
        self.assertFalse(bool(self.template.signature_image))
        self.assertTrue(bool(self.template.logo_image))

    def test_removing_signature_is_rejected_when_image_mode_has_no_replacement(self):
        response = self.edit_template(
            remove_signature="on",
            signature_mode="IMAGE",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please upload a signature image or choose another signature mode.")
        self.template.refresh_from_db()
        self.assertTrue(bool(self.template.signature_image))
        self.assertEqual(self.template.signature_mode, "IMAGE")

    def test_existing_images_are_preserved_when_removal_is_not_selected(self):
        response = self.edit_template(signature_mode="IMAGE")

        self.assertRedirects(
            response,
            reverse("certificate_design_studio"),
            fetch_redirect_response=False,
        )
        self.template.refresh_from_db()
        self.assertEqual(
            self.template.logo_image.name,
            "certificate_templates/logos/existing-logo.png",
        )
        self.assertEqual(
            self.template.signature_image.name,
            "certificate_templates/signatures/existing-signature.png",
        )

    def test_edit_saves_validated_layout_configuration(self):
        layout = {
            "heading": {"x": 42, "y": 76, "font_size": 28, "width": 90},
            "qr": {"x": 80, "y": 8, "size": 70},
        }
        import json

        response = self.edit_template(layout_config=json.dumps(layout))

        self.assertRedirects(
            response,
            reverse("certificate_design_studio"),
            fetch_redirect_response=False,
        )
        self.template.refresh_from_db()
        self.assertEqual(self.template.layout_config["heading"]["x"], 42)
        self.assertEqual(self.template.layout_config["qr"]["x"], 80)
        # Missing layout sections and values receive safe defaults.
        self.assertEqual(self.template.layout_config["participant"]["x"], 50)


