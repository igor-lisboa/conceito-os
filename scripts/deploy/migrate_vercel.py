"""Run the pending database migrations on the Vercel database, from this machine.

Reads DATABASE_URL_READWRITE from .env.vercel (git-ignored; never printed) and runs
`manage.py run_pending_migrations`, which lists what it applies and exits non-zero on failure.

Usage (from the project root):
    python scripts/deploy/migrate_vercel.py              list and apply
    python scripts/deploy/migrate_vercel.py --dry-run    list only

Called by .githooks/pre-push before a push to main. The Vercel production build runs the same
command, so a migration that is already applied is a no-op there.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / ".env.vercel"


def read_database_url(path=ENV_FILE):
    if not path.exists():
        raise SystemExit(f"migrate_vercel: {path.name} not found; cannot reach the Vercel database.")
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("DATABASE_URL_READWRITE="):
            return line.split("=", 1)[1].strip().strip("\"'")
    raise SystemExit("migrate_vercel: DATABASE_URL_READWRITE is missing from .env.vercel.")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    python = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    if not python.exists():
        python = Path(sys.executable)
    env = {**os.environ, "DATABASE_URL_READWRITE": read_database_url()}
    command = [str(python), "manage.py", "run_pending_migrations", *args]
    print("migrate_vercel: running pending migrations on the Vercel database...")
    result = subprocess.run(command, cwd=ROOT, env=env)
    if result.returncode != 0:
        print("migrate_vercel: FAILED. Nothing more is pushed; fix the migration first.")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
