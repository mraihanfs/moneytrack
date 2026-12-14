import os
import shutil
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections


class Command(BaseCommand):
    help = "Development only: start the local PostgreSQL server, then run Django."

    def add_arguments(self, parser):
        parser.add_argument("mode", nargs="?", default="dev", choices=["dev"])
        parser.add_argument("--host", default="127.0.0.1", help="Runserver host.")
        parser.add_argument("--port", default="8000", help="Runserver port.")
        parser.add_argument(
            "--noreload",
            action="store_true",
            help="Disable the runserver auto-reloader.",
        )

    def handle(self, *args, **options):
        if options["mode"] != "dev":
            raise CommandError("Only 'dev' mode is supported.")

        if not settings.DEBUG:
            raise CommandError(
                "'run dev' is development-only and requires DEBUG=True."
            )

        if self._uses_local_database():
            self._start_local_postgres()
        else:
            self.stdout.write(
                self.style.WARNING(
                    "Database is not localhost; skipping local PostgreSQL startup."
                )
            )

        self._check_database_connection()

        addrport = f"{options['host']}:{options['port']}"
        self.stdout.write(self.style.SUCCESS(f"Starting Django on {addrport}..."))
        call_command(
            "runserver",
            addrport,
            use_reloader=not options["noreload"],
        )

    def _database_config(self):
        return settings.DATABASES["default"]

    def _uses_local_database(self):
        host = (self._database_config().get("HOST") or "").lower()
        return host in {"", "localhost", "127.0.0.1", "::1"}

    def _find_pg_ctl(self):
        configured = os.environ.get("PG_CTL_PATH")
        if configured:
            path = Path(configured)
            if path.is_file():
                return path
            raise CommandError(f"PG_CTL_PATH does not exist: {path}")

        on_path = shutil.which("pg_ctl")
        if on_path:
            return Path(on_path)

        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        candidates = sorted(
            (program_files / "PostgreSQL").glob("*/bin/pg_ctl.exe"),
            reverse=True,
        )
        if candidates:
            return candidates[0]

        raise CommandError(
            "pg_ctl was not found. Set PG_CTL_PATH to the pg_ctl executable."
        )

    def _find_pg_data(self, pg_ctl):
        configured = os.environ.get("PGDATA")
        if configured:
            path = Path(configured)
            if path.is_dir():
                return path
            raise CommandError(f"PGDATA does not exist: {path}")

        default_data = pg_ctl.parent.parent / "data"
        if default_data.is_dir():
            return default_data

        raise CommandError(
            "PostgreSQL data directory was not found. Set PGDATA to the data folder."
        )

    def _is_postgres_running(self, pg_ctl, pg_data):
        result = subprocess.run(
            [str(pg_ctl), "status", "-D", str(pg_data)],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0

    def _start_local_postgres(self):
        pg_ctl = self._find_pg_ctl()
        pg_data = self._find_pg_data(pg_ctl)

        if self._is_postgres_running(pg_ctl, pg_data):
            self.stdout.write(
                self.style.SUCCESS(f"PostgreSQL is already running at {pg_data}")
            )
            return

        log_file = Path(settings.BASE_DIR) / "postgres-dev.log"
        ctl_log_file = Path(settings.BASE_DIR) / "postgres-dev-ctl.log"
        self.stdout.write(f"Starting local PostgreSQL from {pg_data}...")
        with ctl_log_file.open("a", encoding="utf-8") as ctl_log:
            result = subprocess.run(
                [
                    str(pg_ctl),
                    "start",
                    "-D",
                    str(pg_data),
                    "-l",
                    str(log_file),
                    "-w",
                    "-t",
                    "30",
                ],
                stdout=ctl_log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode != 0:
            details = ctl_log_file.read_text(encoding="utf-8", errors="replace")
            raise CommandError(
                "Failed to start PostgreSQL:\n"
                f"{details}\n"
                f"See log: {log_file}"
            )

        self.stdout.write(self.style.SUCCESS("PostgreSQL started."))

    def _check_database_connection(self):
        try:
            connections["default"].ensure_connection()
        except Exception as exc:
            raise CommandError(
                f"Django could not connect to the database: {exc}"
            ) from exc
