
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import UserProfile


@require_http_methods(["GET", "POST"])
def login_view(request):
    """
    Handles SatyaChain user login.
    Checks Event Organizer approval before allowing login.
    """

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            # Check whether the user has a profile
            try:
                profile = user.profile

            except UserProfile.DoesNotExist:

                messages.error(
                    request,
                    "Your account profile is missing. Please contact the Super Admin."
                )

                return render(
                    request,
                    "accounts/login.html"
                )

            # Check Event Organizer approval status
            if profile.role == "EVENT_ORGANIZER":

                if profile.approval_status == "PENDING":

                    return render(
                        request,
                        "accounts/login.html",
                        {
                            "approval_message": (
                                "Your Event Organizer account is awaiting "
                                "Super Admin approval. Please try again "
                                "after your account is approved."
                            )
                        }
                    )

                elif profile.approval_status == "REJECTED":

                    return render(
                        request,
                        "accounts/login.html",
                        {
                            "approval_message": (
                                "Your Event Organizer registration has been "
                                "rejected by the Super Admin. Please contact "
                                "the administrator for further information."
                            )
                        }
                    )

                elif profile.approval_status != "APPROVED":

                    messages.error(
                        request,
                        "Your account is not authorized to log in."
                    )

                    return render(
                        request,
                        "accounts/login.html"
                    )

            # Login approved or authorized users
            login(request, user)

            messages.success(
                request,
                f"Welcome to SatyaChain, {user.username}!"
            )

            return redirect("dashboard")

        messages.error(
            request,
            "Invalid username or password. Please try again."
        )

    return render(
        request,
        "accounts/login.html"
    )


@require_http_methods(["POST"])
def logout_view(request):
    """
    Handles SatyaChain user logout.
    """

    logout(request)

    messages.success(
        request,
        "You have successfully logged out."
    )

    return redirect("home")


@require_http_methods(["GET", "POST"])
def register_view(request):
    """
    Handles new Event Organizer registration.
    New organizers require Super Admin approval.
    """

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        # Validate required fields
        if not username or not email or not password or not confirm_password:

            messages.error(
                request,
                "Please fill in all fields."
            )

            return render(
                request,
                "accounts/register.html"
            )

        # Validate password confirmation
        if password != confirm_password:

            messages.error(
                request,
                "Passwords do not match."
            )

            return render(
                request,
                "accounts/register.html"
            )

        # Check username availability
        if User.objects.filter(username=username).exists():

            messages.error(
                request,
                "This username is already taken."
            )

            return render(
                request,
                "accounts/register.html"
            )

        # Check email availability
        if User.objects.filter(email__iexact=email).exists():

            messages.error(
                request,
                "This email address is already registered."
            )

            return render(
                request,
                "accounts/register.html"
            )

        # Validate password strength
        try:

            validate_password(password)

        except ValidationError as error:

            for message in error.messages:

                messages.error(
                    request,
                    message
                )

            return render(
                request,
                "accounts/register.html"
            )

        # Create User and UserProfile
        try:

            with transaction.atomic():

                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password
                )

                UserProfile.objects.create(
                    user=user,
                    role="EVENT_ORGANIZER",
                    approval_status="PENDING"
                )

        except Exception:

            messages.error(
                request,
                "Registration could not be completed. Please try again."
            )

            return render(
                request,
                "accounts/register.html"
            )

        # Registration success
        messages.success(
            request,
            "Registration successful! Your account is waiting for Super Admin approval."
        )

        return redirect("login")

    return render(
        request,
        "accounts/register.html"
    )
