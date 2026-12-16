---
name: migrate-on-push
description: Run the pending database migrations on the Vercel database before every push to main. Use when the user asks to push to main, to run or check pending migrations on Vercel, or to set up the push hook on a clone.
---

# Migrate on push

## What it does

Before a push to `main`, the git `pre-push` hook in `.githooks/pre-push` runs
`scripts/deploy/migrate_vercel.py`. That script reads `DATABASE_URL_READWRITE` from `.env.vercel`
(git-ignored, never printed) and runs `manage.py run_pending_migrations`. A failed migration stops
the push. Pushes to other branches are not affected.

The Vercel production build runs the same command (`vercel_build.py`), so an applied migration is a
no-op there.

## Steps

1. Check what is pending, without changing anything:
   `./.venv/Scripts/python.exe scripts/deploy/migrate_vercel.py --dry-run`
2. To apply by hand (the hook does this on push to `main`):
   `./.venv/Scripts/python.exe scripts/deploy/migrate_vercel.py`
3. Report the database name and host printed, and the migrations applied or "No pending migrations".
4. A failed migration: say so with the output. Do not push to `main` until it is fixed.

## Setup on a clone (once)

`git config core.hooksPath .githooks`

The hook needs the project's `.venv` and a `.env.vercel` with `DATABASE_URL_READWRITE`.

## Rules

- Migrations must be backward compatible: the version still serving may run while the push migrates.
- Never print `.env.vercel` or the database URL. The script prints only the database name and host.
- Do not skip the hook (`--no-verify`) unless the user asks for it.
