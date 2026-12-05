from allauth.account.stages import LoginStage
from django.http import HttpResponseRedirect
from django.urls import reverse


class ApprovalStage(LoginStage):
    """Last sign-in step: stop users an admin has not approved yet.

    It runs after email verification, so a new user first gets the
    verification email, then the "awaiting approval" page. The session is not
    signed in. Deactivated users are stopped earlier by allauth (inactive page).
    """

    key = "approval"

    def handle(self):
        if self.login.user.approved_at is None:
            return HttpResponseRedirect(reverse("awaiting-approval")), False
        return None, True
