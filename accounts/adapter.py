from allauth.account.adapter import DefaultAccountAdapter
from django.db import transaction

from audit.actions import Action
from audit.services import record

from .services import snapshot


class AccountAdapter(DefaultAccountAdapter):
    def get_login_stages(self):
        # Approval comes after email verification (accounts.stages).
        return [*super().get_login_stages(), "accounts.stages.ApprovalStage"]

    def save_user(self, request, user, form, commit=True):
        """Create the account (email or Google sign-up) and audit it in one transaction.

        Only the form's email, names, department and password are used, so a sign-up can
        never set role, staff or approval: new users are pending viewers.
        """
        user.department = form.cleaned_data.get("department", "")
        if not commit:
            return super().save_user(request, user, form, commit=False)
        with transaction.atomic():
            user = super().save_user(request, user, form, commit=True)
            record(
                actor=user,
                action=Action.USER_SIGNUP,
                target=user,
                after=snapshot(user),
                request=request,
            )
        return user
