"""Runs misc/migrate.sh against a temporary git repo, with a fake docker that records the SQL."""
import os
import shutil
import subprocess

import pytest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "misc", "migrate.sh")

FAKE_DOCKER = r"""#!/bin/bash
last="${!#}"
case "$*" in
    *pg_dump*) echo dump ;;
    *python3*) cat >>"$FAKE_DIR/messages" ;;
    *"SELECT name FROM hestia.migrations"*) cat "$FAKE_DIR/applied" 2>/dev/null; exit 0 ;;
    *"CREATE TABLE IF NOT EXISTS hestia.migrations"*) exit 0 ;;
    *psql*)
        [[ "$last" == *BROKEN* ]] && { echo "ERROR: broken"; exit 1; }
        echo "$last" >>"$FAKE_DIR/sql"
        sed -nE "s/^INSERT INTO hestia.migrations \(name\) VALUES \('(.*)'\);$/\1/p" <<<"$last" >>"$FAKE_DIR/applied" ;;
esac
"""


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "misc" / "sql").mkdir(parents=True)
    shutil.copy(SCRIPT, root / "misc" / "migrate.sh")
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "docker").write_text(FAKE_DOCKER)
    (fake / "docker").chmod(0o755)
    env = {
        **os.environ,
        "FAKE_DIR": str(tmp_path),
        "MIGRATE_BACKUP_DIR": str(tmp_path / "backups"),
        "PATH": f"{fake}:{os.environ['PATH']}",
    }

    class Repo:
        def git(self, *args):
            subprocess.run(
                ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                cwd=root, check=True, capture_output=True,
            )

        def add(self, name, sql):
            (root / "misc" / "sql" / name).write_text(sql)
            self.git("add", "-A")
            self.git("commit", "-m", name)

        def run(self):
            return subprocess.run(["bash", "misc/migrate.sh"], cwd=root, env=env, capture_output=True, text=True)

        def read(self, name):
            path = tmp_path / name
            return path.read_text() if path.exists() else ""

        def backups(self):
            return list((tmp_path / "backups").glob("*.dump"))

    r = Repo()
    r.git("init", "-q")
    r.git("add", "-A")
    r.git("commit", "-m", "init")
    return r


def test_nothing_to_do(repo):
    assert repo.run().returncode == 0
    assert repo.read("sql") == ""


def test_applies_in_order_and_only_once(repo):
    repo.add("20260102_1200_second.sql", "SELECT 2;")
    repo.add("20260101_1200_first.sql", "SELECT 1;")
    assert repo.run().returncode == 0
    sql = repo.read("sql")
    assert sql.index("SELECT 1;") < sql.index("SELECT 2;")
    assert repo.run().returncode == 0
    assert repo.read("sql") == sql
    assert len(repo.backups()) == 1
    assert repo.read("messages").count("applied") == 2


def test_failure_blocks_later_files_until_fixed(repo):
    repo.add("20260101_1200_first.sql", "BROKEN;")
    repo.add("20260102_1200_second.sql", "SELECT 2;")
    assert repo.run().returncode == 1
    assert repo.read("sql") == ""
    assert "failed" in repo.read("messages")

    repo.add("20260101_1200_first.sql", "SELECT 1;")
    assert repo.run().returncode == 0
    assert "SELECT 2;" in repo.read("sql")


@pytest.mark.parametrize("name, sql", [
    ("add_target.sql", "SELECT 1;"),
    ("20260101_1200_it's.sql", "SELECT 1;"),
    ("20260101_1200_tx.sql", "BEGIN;\nSELECT 1;\nCOMMIT;"),
    ("20260101_1200_tx.sql", "SELECT 1;\n  commit ;"),
])
def test_rejects_bad_files(repo, name, sql):
    repo.add(name, sql)
    assert repo.run().returncode == 1
    assert repo.read("sql") == ""


def test_allows_plpgsql_block(repo):
    repo.add("20260101_1200_block.sql", "DO $$\nBEGIN\n  PERFORM 1;\nEND;\n$$;")
    assert repo.run().returncode == 0


def test_keeps_last_five_backups(repo):
    for i in range(1, 8):
        repo.add(f"2026010{i}_1200_m.sql", f"SELECT {i};")
        assert repo.run().returncode == 0
    assert len(repo.backups()) == 5
