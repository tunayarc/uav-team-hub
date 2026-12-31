"""Run the tests on a real PostgreSQL, as the two database users of a server.

    python tools/postgres_tests.py --bin <PostgreSQL's bin folder> [--parts 12] [pytest arguments]

It starts a PostgreSQL of its own in a temporary folder, on this computer's own address and a
free port, creates the users with deploy/postgresql.sql, and removes everything at the end.
Nothing is installed, and no existing database is touched. On Windows the official zip version
is enough: https://www.postgresql.org/download/windows/

The tests are dealt out to several processes, each with a test database of its own. With
--keep the server stays up and its addresses are printed; Ctrl+C ends it.
"""

import argparse
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER, SITE = "uavhub_owner", "uavhub"
PRIVATE_TEXT = "private-text-9417@metu.edu.tr"  # must not reach PostgreSQL's log


class Server:
    def __init__(self, bin_folder: Path, folder: Path):
        self.bin, self.folder = bin_folder, folder
        self.data, self.log = folder / "data", folder / "postgres.log"
        self.passwords = {name: secrets.token_hex(16) for name in ("postgres", OWNER, SITE)}
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            self.port = free.getsockname()[1]

    def tool(self, name: str, *args: str, user: str = "postgres") -> None:
        done = subprocess.run(
            [str(self.bin / name), *args],
            env=os.environ | {"PGPASSWORD": self.passwords[user], "PGCLIENTENCODING": "UTF8"},
            stdin=subprocess.DEVNULL,
            stdout=self.output,
            stderr=subprocess.STDOUT,
        )
        if done.returncode:
            self.output.flush()
            raise SystemExit(f"{name} failed:\n{(self.folder / 'tools.log').read_text('utf-8')}")

    def psql(self, *args: str) -> None:
        where = ["-h", "127.0.0.1", "-p", str(self.port), "-U", "postgres", "-d", "postgres"]
        self.tool("psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", *where, *args)

    def start(self) -> None:
        self.output = (self.folder / "tools.log").open("w", encoding="utf-8")
        secret = self.folder / "password"
        secret.write_text(self.passwords["postgres"], "ascii")
        locale = ["--encoding=UTF8", "--locale=C", "--locale-provider=icu", "--icu-locale=en-US"]
        access = ["-U", "postgres", "-A", "scram-sha-256", f"--pwfile={secret}"]
        self.tool("initdb", "-D", str(self.data), "--no-sync", *locale, *access)
        secret.unlink()
        # Speed instead of safety against a power cut: this data is thrown away.
        options = (
            f"-p {self.port} -c listen_addresses=127.0.0.1 -c max_connections=200 "
            "-c fsync=off -c synchronous_commit=off -c full_page_writes=off "
            # Its workers belong to the administrator: no other user can drop a database they visit.
            "-c autovacuum=off"
        )
        if os.name != "nt":
            options += f" -c unix_socket_directories={self.folder}"
        self.tool("pg_ctl", "-D", str(self.data), "-l", str(self.log), "-o", options, "-w", "start")
        self.psql("-f", str(ROOT / "deploy/postgresql.sql"))
        for user in (OWNER, SITE):
            self.psql("-c", f"ALTER ROLE {user} PASSWORD '{self.passwords[user]}'")
        self.psql("-c", f"ALTER ROLE {OWNER} CREATEDB")  # only here: for the test databases

    def stop(self) -> None:
        if (self.data / "postmaster.pid").exists():
            self.tool("pg_ctl", "-D", str(self.data), "-m", "immediate", "-w", "stop")
        self.output.close()

    def url(self, user: str) -> str:
        return f"postgres://{user}:{self.passwords[user]}@127.0.0.1:{self.port}/uavhub"


def run_tests(server: Server, parts: int, extra: list[str]) -> int:
    pytest = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    env = os.environ | {
        "PYTHONUTF8": "1",
        "DATABASE_URL": server.url(OWNER),
        "POSTGRESQL_BIN": str(server.bin),
        "TEST_SITE_USER": SITE,
        "TEST_SITE_PASSWORD": server.passwords[SITE],
        "TEST_PRIVATE_TEXT": PRIVATE_TEXT,
        "TEST_ADMIN_PASSWORD": server.passwords["postgres"],
    }
    listed = subprocess.run(
        [*pytest, "--collect-only", *extra],
        cwd=ROOT,
        env=env,
        capture_output=True,
        encoding="utf-8",
    )
    tests = [line for line in listed.stdout.splitlines() if re.match(r"[\w/]+\.py::", line)]
    if not tests:
        print(listed.stdout[-3000:], listed.stderr[-3000:])
        return 1
    running, started = [], time.monotonic()
    for part in range(min(parts, len(tests))):
        names = server.folder / f"{part}.args"
        names.write_text("\n".join(tests[part::parts]), "utf-8")
        out = (server.folder / f"{part}.log").open("w", encoding="utf-8")
        own = env | {"TEST_DATABASE_NAME": f"test_uavhub_{part}"}
        command = [*pytest, f"@{names}"]
        running.append(
            (part, out, subprocess.Popen(command, cwd=ROOT, env=own, stdout=out, stderr=out))
        )
    failed, totals = 0, {}
    for part, out, process in running:
        code = process.wait()
        out.close()
        text = (server.folder / f"{part}.log").read_text("utf-8", "replace")
        for number, word in re.findall(r"(\d+) (passed|failed|error|skipped)", text[-300:]):
            totals[word] = totals.get(word, 0) + int(number)
        if code:
            failed += 1
            print(f"--- part {part}, exit code {code}\n{text[-6000:]}")
    took = time.monotonic() - started
    print(f"{len(tests)} tests on PostgreSQL as {SITE}: {totals} in {took:.0f} s")
    if PRIVATE_TEXT in server.log.read_text("utf-8", "replace"):
        failed += 1
        print("PostgreSQL's log holds a value from a failed statement.")
    return failed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bin", type=Path, required=True, help="where initdb and pg_ctl are")
    parser.add_argument("--parts", type=int, default=min(12, max(1, (os.cpu_count() or 2) // 2)))
    parser.add_argument("--keep", action="store_true", help="run no tests, only the server")
    options, extra = parser.parse_known_args()
    folder = Path(tempfile.mkdtemp(prefix="uav-pg-run-"))
    server = Server(options.bin.resolve(), folder)
    try:
        server.start()
        if not options.keep:
            return 1 if run_tests(server, options.parts, extra) else 0
        print(f"owner: {server.url(OWNER)}\nsite:  {server.url(SITE)}", flush=True)
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        server.stop()
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
