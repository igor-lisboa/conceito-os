from .models import Membership


def organization_switcher(request):
    """The organizations this person belongs to, for the top-bar switcher (AUTH-013).

    Empty unless the person belongs to more than one, so the switcher only appears when needed.
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"switchable_memberships": []}
    memberships = list(Membership.objects.select_related("organization").filter(user=user))
    return {"switchable_memberships": memberships if len(memberships) > 1 else []}
