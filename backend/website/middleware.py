from urllib.parse import urlsplit

from allauth.mfa.models import Authenticator
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse


class RequireMFAEnrollmentMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and not is_mfa_enabled(
            user, [Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN]
        ):
            mfa_path = reverse("mfa_index")
            logout_path = reverse("account_logout")
            reauthentication_path = reverse("account_reauthenticate")
            static_path = urlsplit(settings.STATIC_URL).path
            if not (
                request.path_info.startswith(mfa_path)
                or request.path_info == logout_path
                or request.path_info.startswith(reauthentication_path)
                or (static_path and request.path_info.startswith(static_path))
            ):
                return redirect(mfa_path)

        return self.get_response(request)
