"""Shared database connection for the Job Hunt Monitor.

The connection string comes ONLY from the DATABASE_URL
environment variable. There is deliberately no default
password in this file — this repo is public, so no credential
may ever be committed here.

Set it in PowerShell before running any script, replacing
<your-password> with the password you chose when you created
your local Postgres container:

    $env:DATABASE_URL = "postgresql://postgres:<your-password>@localhost:5436/jobhunt"

If DATABASE_URL is not set, connect() raises a clear error
telling you exactly what to run.
"""

import os

import psycopg


def _database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set.\n"
            "Set it in PowerShell first, replacing <your-password> "
            "with your local Postgres password:\n"
            '  $env:DATABASE_URL = "postgresql://postgres:'
            '<your-password>@localhost:5436/jobhunt"'
        )
    return url


def connect():
    """Return a new connection to the jobhunt database."""
    return psycopg.connect(_database_url())
