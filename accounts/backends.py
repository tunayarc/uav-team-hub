from allauth.account.auth_backends import AuthenticationBackend


class ApprovedUserBackend(AuthenticationBackend):
    """allauth's email backend, plus: only approved users can be signed in.

    Django calls `user_can_authenticate` both at sign-in and on every request
    (through `get_user`), so a user who is deactivated, or was never approved,
    has no working session anywhere: allauth, Django admin, or an old cookie.
    With the right password, allauth still learns who it was and shows the
    "awaiting approval" or "inactive" page (see accounts.stages).
    """

    def user_can_authenticate(self, user):
        approved = getattr(user, "approved_at", None) is not None
        return approved and super().user_can_authenticate(user)
