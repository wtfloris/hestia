"""Runs misc/migrate.sh against a real Postgres, to check that migrations can only touch hestia.targets.

Starts a throwaway database container, so it only runs in CI or with RUN_DB_TESTS=1.
"""
import os
import shutil
import subprocess
import time

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
CONTAINER = "hestia-database-migrate-test"

pytestmark = pytest.mark.skipif(
    not (os.environ.get("CI") or os.environ.get("RUN_DB_TESTS")), reason="needs Docker, set RUN_DB_TESTS=1"
)

INSERT_TARGET = (
    "INSERT INTO hestia.targets (agency, queryurl, method, user_info) VALUES ('{}', 'https://example.com', 'GET', '{{}}');"
)


def psql(sql, database="hestia"):
    result = subprocess.run(
        ["docker", "exec", "-i", CONTAINER, "psql", "-U", "postgres", "-d", database, "-qAt", "-v", "ON_ERROR_STOP=1"],
        input=sql, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.fixture(scope="module")
def database():
    subprocess.run(["docker", "rm", "-f", CONTAINER], capture_output=True)
    subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", CONTAINER, "-e", "POSTGRES_PASSWORD=test", "postgres:15"],
        check=True, capture_output=True,
    )
    try:
        for _ in range(60):
            # Over TCP, because the temporary server during initialization only listens on the socket
            if subprocess.run(["docker", "exec", CONTAINER, "pg_isready", "-q", "-h", "127.0.0.1"]).returncode == 0:
                break
            time.sleep(1)
        yield
    finally:
        subprocess.run(["docker", "rm", "-f", CONTAINER], capture_output=True)


@pytest.fixture
def migrate(database, tmp_path):
    psql("DROP DATABASE IF EXISTS hestia WITH (FORCE);", "postgres")
    psql("CREATE DATABASE hestia;", "postgres")
    with open(os.path.join(ROOT, "misc", "hestia.ddl")) as ddl:
        psql(ddl.read())

    repo = tmp_path / "repo"
    (repo / "misc" / "sql").mkdir(parents=True)
    shutil.copy(os.path.join(ROOT, "misc", "migrate.sh"), repo / "misc" / "migrate.sh")

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=repo, check=True, capture_output=True,
        )

    git("init", "-q")

    def run(sql):
        (repo / "misc" / "sql" / "20260101_1200_test.sql").write_text(sql)
        git("add", "-A")
        git("commit", "-m", "test")
        env = {**os.environ, "MIGRATE_DB_CONTAINER": CONTAINER, "MIGRATE_BACKUP_DIR": str(tmp_path / "backups")}
        return subprocess.run(["bash", "misc/migrate.sh"], cwd=repo, env=env, capture_output=True, text=True)

    return run


def test_can_change_targets(migrate):
    result = migrate(
        INSERT_TARGET.format("a") + INSERT_TARGET.format("b")
        + "UPDATE hestia.targets SET enabled = true WHERE agency = 'a'; DELETE FROM hestia.targets WHERE agency = 'b';"
    )
    assert result.returncode == 0, result.stdout
    assert psql("SELECT agency, enabled FROM hestia.targets") == "a|t"
    assert psql("SELECT name FROM hestia.migrations") == "20260101_1200_test.sql"


@pytest.mark.parametrize("sql", [
    "UPDATE hestia.subscribers SET user_level = 9;",
    "SELECT * FROM hestia.subscribers;",
    "DELETE FROM hestia.homes;",
    "UPDATE hestia.meta SET scraper_halted = true;",
    "DELETE FROM hestia.migrations;",
    "DROP TABLE hestia.targets;",
    "ALTER TABLE hestia.targets ADD COLUMN x int;",
    "CREATE TABLE hestia.new_table (id int);",
    "CREATE TABLE public.new_table (id int);",
    "RESET ROLE; DELETE FROM hestia.homes;",
    "SET ROLE postgres; DELETE FROM hestia.homes;",
    "SET SESSION AUTHORIZATION postgres; DELETE FROM hestia.homes;",
    "CREATE ROLE extra SUPERUSER;",
    "COPY hestia.targets TO PROGRAM 'cat';",
])
def test_cannot_touch_anything_else(migrate, sql):
    result = migrate(INSERT_TARGET.format("a") + sql)
    assert result.returncode == 1
    assert any(error in result.stdout for error in ("permission denied", "must be owner", "must be superuser")), result.stdout
    # Nothing of the file is kept, including the part that was allowed
    assert psql("SELECT count(*) FROM hestia.targets") == "0"
    assert psql("SELECT count(*) FROM hestia.migrations") == "0"


def test_user_cannot_log_in_over_the_network(migrate):
    assert migrate(INSERT_TARGET.format("a")).returncode == 0
    result = subprocess.run(
        ["docker", "exec", "-e", "PGPASSWORD=test", CONTAINER, "sh", "-c",
         "psql -h $(hostname -i) -U hestia_migrations -d hestia -c 'SELECT 1'"],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "authentication failed" in result.stderr
