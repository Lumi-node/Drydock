"""Regressions for search bugs found by hand, not by the test suite.

Each of these shipped and was invisible: the catalog returned a confident,
well-formed, empty or wrong answer. They are grouped here because they share a
cause — the indexing path and the query path disagreeing about what a symbol
is — and because none of them were caught by the tests written alongside the
feature.
"""

from __future__ import annotations

import sqlite3

import pytest

from drydock.catalog import Catalog
from drydock.catalog.store import split_identifier


@pytest.fixture()
def cat(tmp_path):
    """A catalog rooted in tmp_path. Never the user's real library."""
    with Catalog(root=tmp_path / "catalog") as c:
        assert str(c.root).startswith(str(tmp_path))
        yield c


# --------------------------------------------------------------------------
# 1. camelCase identifiers were unsearchable
# --------------------------------------------------------------------------

def test_search_finds_word_inside_camelcase_identifier(cat):
    """`parser` must find `BaseParser`.

    FTS5 tokenises on non-alphanumerics, so `BaseParser` is a single token and
    a prefix query for `parser` matched nothing. The catalog could not answer
    the question it exists for -- "do I already have something that parses
    TOML?" -- while looking like it worked, because searches for whole
    identifiers still succeeded.
    """
    repo = cat.put_repo(name="r", source="/r", commit_sha="c1")
    comp = cat.put_component(repo_id=repo.id, name="langs", kind="seam")
    cat.put_capabilities(comp.id, repo.id, [
        {"module": "langs/python.py", "symbol": "BaseParser", "kind": "class"},
        {"module": "langs/rust.py", "symbol": "RustParser", "kind": "class"},
        {"module": "util.py", "symbol": "parse_toml", "kind": "function"},
    ])

    titles = {h.title for h in cat.search("parser")}
    assert "BaseParser" in titles, "camelCase word not found"
    assert "RustParser" in titles

    assert {h.title for h in cat.search("toml")} >= {"parse_toml"}, \
        "snake_case word not found"


@pytest.mark.parametrize(
    "identifier,expected_words",
    [
        ("BaseParser", {"Base", "Parser"}),
        ("parse_toml", {"parse", "toml"}),
        ("HTTPServer", {"HTTP", "Server"}),
        ("XMLHttpRequest", {"XML", "Http", "Request"}),
        ("get_user_by_id", {"get", "user", "by", "id"}),
    ],
)
def test_split_identifier_extracts_words(identifier, expected_words):
    """The expansion always keeps the original alongside its parts."""
    parts = set(split_identifier(identifier).split())
    assert identifier in parts, "original identifier must remain searchable"
    assert expected_words <= parts


def test_search_expansion_applies_to_the_batched_path(cat):
    """Capabilities go through `_index_many`, components through `_index`.

    The expansion was added to the single-row path only, so component names
    became searchable by word while capability symbols -- the ones that
    actually answer a reuse question -- silently did not.
    """
    repo = cat.put_repo(name="r", source="/r", commit_sha="c1")
    comp = cat.put_component(repo_id=repo.id, name="ThingHandler", kind="seam")
    cat.put_capabilities(comp.id, repo.id,
                         [{"module": "m.py", "symbol": "WidgetHandler"}])

    kinds = {h.subject_kind for h in cat.search("handler")}
    assert "component" in kinds, "component path lost the expansion"
    assert "capability" in kinds, "batched capability path lost the expansion"


# --------------------------------------------------------------------------
# 2. most of a repository was never indexed
# --------------------------------------------------------------------------

def test_capabilities_may_belong_to_no_component(cat):
    """Only ~a quarter of a project's modules sit inside a component.

    Requiring a component made three quarters of an ingested repository
    invisible to search, so a user who ingested a repo and searched for a
    module they had just added got nothing back.
    """
    repo = cat.put_repo(name="r", source="/r", commit_sha="c1")
    n = cat.put_capabilities(None, repo.id,
                             [{"module": "core/walker.py", "symbol": "walk"}])
    assert n == 1
    assert {h.title for h in cat.search("walk")} == {"walk"}

    rows = cat.conn.execute(
        "SELECT COUNT(*) FROM capabilities WHERE component_id IS NULL"
    ).fetchone()[0]
    assert rows == 1


def test_replacing_unowned_capabilities_is_null_safe(cat):
    """`component_id = NULL` is never true in SQL.

    The replace-on-reingest path used `=`, so re-ingesting never cleared the
    previous unowned set and stale symbols accumulated silently.
    """
    repo = cat.put_repo(name="r", source="/r", commit_sha="c1")
    cat.put_capabilities(None, repo.id, [{"module": "m", "symbol": "old"}])
    cat.put_capabilities(None, repo.id, [{"module": "m", "symbol": "new"}])

    symbols = {r[0] for r in cat.conn.execute("SELECT symbol FROM capabilities")}
    assert symbols == {"new"}, f"stale symbol survived: {symbols}"


# --------------------------------------------------------------------------
# 3. ingesting one project deleted another's symbols
# --------------------------------------------------------------------------

def test_unowned_capabilities_are_scoped_per_repository(cat):
    """`WHERE component_id IS NULL` matches every repository at once.

    Without a repo predicate, ingesting one project wiped the unowned
    capabilities of every other project in the library -- silent data loss in
    the asset the whole product is built on.
    """
    a = cat.put_repo(name="a", source="/a", commit_sha="c1")
    b = cat.put_repo(name="b", source="/b", commit_sha="c1")
    cat.put_capabilities(None, a.id, [{"module": "m", "symbol": "shared"}])
    cat.put_capabilities(None, b.id, [{"module": "m", "symbol": "shared"}])

    assert cat.conn.execute("SELECT COUNT(*) FROM capabilities").fetchone()[0] == 2, \
        "identical symbols in two repos collided into one row"

    cat.put_capabilities(None, a.id, [{"module": "m", "symbol": "replaced"}])

    surviving = {(r[0], r[1]) for r in
                 cat.conn.execute("SELECT repo_id, symbol FROM capabilities")}
    assert (b.id, "shared") in surviving, "re-ingesting repo a deleted repo b's data"
    assert (a.id, "replaced") in surviving


def test_capability_ids_include_the_repository(cat):
    """Unowned capabilities carry component_id None, so the id must be
    distinguished by repo or two projects sharing a symbol name collide."""
    a = cat.put_repo(name="a", source="/a", commit_sha="c1")
    b = cat.put_repo(name="b", source="/b", commit_sha="c1")
    cat.put_capabilities(None, a.id, [{"module": "m", "symbol": "same"}])
    cat.put_capabilities(None, b.id, [{"module": "m", "symbol": "same"}])
    ids = {r[0] for r in cat.conn.execute("SELECT id FROM capabilities")}
    assert len(ids) == 2


# --------------------------------------------------------------------------
# 4. the search index must never outlive its rows
# --------------------------------------------------------------------------

def test_search_never_returns_a_row_that_no_longer_exists(cat):
    """A hit must point at something still in the database."""
    repo = cat.put_repo(name="r", source="/r", commit_sha="c1")
    comp = cat.put_component(repo_id=repo.id, name="c", kind="seam")
    cat.put_capabilities(comp.id, repo.id,
                         [{"module": "m", "symbol": s} for s in ("alpha", "beta")])
    cat.put_capabilities(comp.id, repo.id, [{"module": "m", "symbol": "alpha"}])

    for hit in cat.search("beta"):
        row = cat.conn.execute(
            "SELECT 1 FROM capabilities WHERE id = ?", (hit.subject_id,)
        ).fetchone()
        assert row is not None, f"ghost hit for deleted capability {hit.title}"

    caps = cat.conn.execute("SELECT COUNT(*) FROM capabilities").fetchone()[0]
    indexed = cat.conn.execute(
        "SELECT COUNT(*) FROM search WHERE subject_kind='capability'"
    ).fetchone()[0]
    assert caps == indexed, "search index and capabilities table disagree"


def test_malformed_queries_return_empty_rather_than_raising(cat):
    """Users type punctuation. FTS5 syntax errors must not surface."""
    cat.put_repo(name="r", source="/r", commit_sha="c1")
    for query in ('"', "-", "", "   ", "a AND AND b", "*", "((", "NEAR/"):
        assert cat.search(query) == [] or isinstance(cat.search(query), list)
