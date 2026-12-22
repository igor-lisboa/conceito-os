#!/usr/bin/env python
"""Command-line entry point for Django administrative tasks."""

import os
import sys


def main():
    # `manage.py test` uses the test settings (no HTTPS redirect, fast hashing), unless told otherwise.
    default = "config.settings.test" if len(sys.argv) > 1 and sys.argv[1] == "test" else "config.settings.base"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", default)
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
