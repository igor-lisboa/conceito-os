from django.http import Http404

from .daily import run_once_per_day


class DailyJobsMiddleware:
    """Runs the daily jobs from the first page load of the day (DLV-080, NTF-007).

    Only GET requests trigger a job, so a form post never waits for it.
    """

    JOBS = {
        "due_reminders": "apps.tasks.notify:send_due_reminders",
        "overdue_alerts": "apps.finance.overdue:send_overdue_alerts",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "GET":
            for name, target in self.JOBS.items():
                run_once_per_day(name, _resolve(target))
        return self.get_response(request)


def _resolve(target):
    from importlib import import_module

    module, func = target.split(":")
    return getattr(import_module(module), func)


class StaffOnlyAdminMiddleware:
    """D-127, UXC-31: the Django admin answers with the same 404 as an unknown page
    for anyone who is not platform staff."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/admin/") and not (request.user.is_authenticated and request.user.is_staff):
            raise Http404("Not found.")
        return self.get_response(request)
