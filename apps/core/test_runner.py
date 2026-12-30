"""The test runner of the project."""

import unittest

from django.test.runner import DiscoverRunner
from django.utils import translation


class _LanguageResetResult(unittest.TextTestResult):
    """A page opened in another language leaves it active in the process. On the site the next request chooses again;
    a test that calls the domain directly would inherit it, and pass or fail by the order of the suite."""

    def stopTest(self, test):  # noqa: N802 (unittest's name)
        super().stopTest(test)
        translation.deactivate()


class ProjectTestRunner(DiscoverRunner):
    def get_resultclass(self):
        return super().get_resultclass() or _LanguageResetResult
