"""Settings for the end-to-end browser tests (e2e/, DLV-200).

The same as the test settings, with the test database in a temporary file: a browser asks for several pages at the
same time, and SQLite in memory has one connection that threads cannot share. Django creates the file and deletes it.
"""

import os
import tempfile

from .test import *  # noqa: F401,F403
from .test import DATABASES, TEST_DATABASE_MODE

if TEST_DATABASE_MODE != "postgres":
    # One file for each process, so the test files can run at the same time.
    _file = os.path.join(tempfile.gettempdir(), f"midiaos-e2e-{os.getpid()}.sqlite3")
    DATABASES["default"].update({
        "NAME": _file,
        "TEST": {"NAME": _file},
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
    })
