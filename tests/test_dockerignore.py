"""The image must contain everything init_db() needs at runtime.

This exists because it did not. `.dockerignore` excluded `migrations/` while
`alembic.ini` was copied in, so in the built image `Config("alembic.ini")`
pointed at a `script_location` that was not there. `init_db()` catches that
exception and falls back to `create_all`, printing a warning - so the container
started, logged "Migrations unavailable", and worked, until a column was added
to an existing table. The migration system was dead in the only artifact that
ships, and nothing failed.

A pattern file is easy to break and hard to notice. These tests read the two
files and assert the contract between them, rather than trusting either.
"""
import fnmatch
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def _ignore_rules():
    """Every non-comment line in .dockerignore, minus negations."""
    rules = []
    for line in _read(".dockerignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        rules.append(line)
    return rules


def _is_ignored(path, rules):
    """Docker's rule set, close enough for the paths this repo has.

    A later negation re-includes; the last matching rule wins.
    """
    ignored = False
    for rule in rules:
        negate = rule.startswith("!")
        pattern = rule[1:] if negate else rule
        anchored = pattern.startswith("/")
        pattern = pattern.lstrip("/")

        matched = fnmatch.fnmatch(path, pattern)
        if not matched and anchored:
            matched = path == pattern or path.startswith(pattern + "/")
        if not matched:
            # `migrations` means the directory and everything under it
            matched = path == pattern or path.startswith(pattern + "/")
        if not matched and pattern.startswith("*."):
            matched = fnmatch.fnmatch(os.path.basename(path), pattern)
        if matched:
            ignored = not negate
    return ignored


def test_migrations_directory_reaches_the_image():
    """`script_location` in alembic.ini must survive .dockerignore.

    init_db() builds Config(<root>/alembic.ini) and calls upgrade("head"). If
    the script location is missing from the image, that raises and the app
    silently degrades to create_all.
    """
    ini = _read("alembic.ini")
    match = re.search(r"^script_location\s*=\s*(\S+)", ini, re.M)
    assert match, "alembic.ini has no script_location"
    location = match.group(1)

    rules = _ignore_rules()
    assert not _is_ignored(location, rules), (
        f".dockerignore excludes {location!r}, which alembic.ini names as "
        f"script_location. In the built image init_db() would fail and fall "
        f"back to create_all, so migrations would never run."
    )

    # and the files inside it, not just the directory name
    for path in ("migrations/env.py", "migrations/script.py.mako"):
        assert not _is_ignored(path, rules), (
            f".dockerignore excludes {path!r}, which alembic needs at runtime"
        )

    versions = os.path.join(ROOT, "migrations", "versions")
    assert os.path.isdir(versions), "migrations/versions/ is missing"
    assert any(f.endswith(".py") for f in os.listdir(versions)), (
        "migrations/versions/ has no revision file, so upgrade() has nothing to apply"
    )


def test_alembic_ini_reaches_the_image():
    """init_db() reads <root>/alembic.ini directly."""
    rules = _ignore_rules()
    assert not _is_ignored("alembic.ini", rules), (
        ".dockerignore excludes alembic.ini, so init_db() cannot build its Config"
    )


def test_the_fallback_that_hides_this_is_still_named():
    """The fallback must stay loud. If it ever becomes silent, this bug is
    invisible again even when the files are missing."""
    database = _read(os.path.join("modules", "database.py"))
    assert "Migrations unavailable" in database, (
        "init_db()'s create_all fallback no longer prints a warning; a missing "
        "migrations/ directory would then be completely silent"
    )
    assert "create_all" in database
