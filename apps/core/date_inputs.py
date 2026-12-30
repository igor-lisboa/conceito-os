"""Date fields the browser draws (NFR-004).

A browser only shows the value of a date field written as 2026-12-30. Django writes it in the page language
(30/12/2026 in Portuguese), so a saved date would open blank. These widgets always write the browser's form.
"""

from django import forms


class DayInput(forms.DateInput):
    """One day."""

    input_type = "date"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%d")


class MonthInput(forms.DateInput):
    """One month, kept as its first day."""

    input_type = "month"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m")
