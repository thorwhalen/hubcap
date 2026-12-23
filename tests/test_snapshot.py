"""Offline tests for hubcap.snapshot: a fake client stands in for GitHub."""

import json

import pytest

from hubcap.snapshot import snapshot_github


class FakeClient:
    def __init__(self):
        self.issue_calls = []
        self.items = [
            {"number": 1, "title": "bug", "body": "b", "state": "open",
             "user": {"login": "ann"}, "updated_at": "2026-01-01T00:00:00Z",
             "html_url": "https://x/1"},
            {"number": 2, "title": "pr", "body": "p", "state": "open",
             "pull_request": {}, "user": {"login": "bob"},
             "updated_at": "2026-01-02T00:00:00Z", "html_url": "https://x/2"},
        ]

    def repos(self, org):
        return [f"{org}/a"]

    def issues(self, repo, since):
        self.issue_calls.append(since)
        return [i for i in self.items if i["updated_at"] > since]

    def comments(self, repo, item):
        if item["number"] == 2:
            return [{"body": "nit", "user": {"login": "cy"}, "path": "f.py",
                     "created_at": "t"}]
        return []

    def discussions(self, repo, since):
        return [{"number": 3, "title": "d", "body": "db", "updatedAt": "2026-01-03T00:00:00Z",
                 "url": "https://x/3", "author": {"login": "di"}, "category": {"name": "Q"},
                 "comments_data": [{"body": "top", "author": {"login": "e"}, "createdAt": "t",
                                    "replies": {"nodes": [{"body": "re", "author": {"login": "f"},
                                                           "createdAt": "t"}]}}]}
                ] if since < "2026-01-03T00:00:00Z" else []


def test_snapshot_writes_markdown_index_and_raw():
    store, client = {}, FakeClient()
    counts = snapshot_github(["org"], store=store, client=client)
    assert counts == {"issues": 1, "pulls": 1, "discussions": 1}
    assert "org/a/issues/1.md" in store and "org/a/pulls/2.md" in store
    assert "on `f.py`" in store["org/a/pulls/2.md"]
    md = store["org/a/discussions/3.md"]
    assert "top" in md and "re" in md
    assert len(store["index.jsonl"].splitlines()) == 3
    assert all(json.loads(l) for l in store["raw.jsonl"].splitlines())


def test_rerun_is_incremental():
    store, client = {}, FakeClient()
    snapshot_github(["org/a"], store=store, client=client)
    counts = snapshot_github(["org/a"], store=store, client=client)
    assert client.issue_calls[-1] == "2026-01-02T00:00:00Z"
    assert counts == {"issues": 0, "pulls": 0, "discussions": 0}
    assert len(store["index.jsonl"].splitlines()) == 3  # earlier items stay indexed


def test_full_refetches_everything():
    store, client = {}, FakeClient()
    snapshot_github(["org/a"], store=store, client=client)
    counts = snapshot_github(["org/a"], store=store, client=client, full=True)
    assert counts["issues"] == 1 and counts["pulls"] == 1


def test_snapshot_into_a_folder_that_does_not_exist_yet(tmp_path):
    root = tmp_path / "new" / "snapshot"
    snapshot_github(["org"], store=str(root), client=FakeClient())
    assert "bug" in (root / "org" / "a" / "issues" / "1.md").read_text()
    assert len((root / "index.jsonl").read_text().splitlines()) == 3
    assert len((root / "raw.jsonl").read_text().splitlines()) == 3
    counts = snapshot_github(["org"], store=str(root), client=FakeClient())
    assert counts == {"issues": 0, "pulls": 0, "discussions": 0}  # the marks were kept


@pytest.mark.parametrize("own_state", [False, True])
def test_items_of_a_run_that_stopped_halfway_are_indexed(own_state):
    class RateLimited(FakeClient):
        def issues(self, repo, since):
            if repo == "org/b":
                raise RuntimeError("rate limit")
            return super().issues(repo, since)

    store, state = {}, {} if own_state else None
    with pytest.raises(RuntimeError, match="rate limit"):
        snapshot_github(["org/a", "org/b"], store=store, state=state, client=RateLimited())
    snapshot_github(["org/a", "org/b"], store=store, state=state, client=FakeClient())
    keys = [json.loads(line)["key"] for line in store["index.jsonl"].splitlines()]
    assert {k.split("/")[1] for k in keys} == {"a", "b"} and len(keys) == 6
    assert len(store["raw.jsonl"].splitlines()) == 6


def test_an_item_is_indexed_before_its_repository_is_marked():
    class FailingOnce(dict):
        failed = False

        def __setitem__(self, key, value):
            if key == "index.jsonl" and not self.failed:
                self.failed = True
                raise OSError("disk full")
            super().__setitem__(key, value)

    store = FailingOnce()
    with pytest.raises(OSError, match="disk full"):
        snapshot_github(["org/a"], store=store, client=FakeClient())
    snapshot_github(["org/a"], store=store, client=FakeClient())
    assert len(store["index.jsonl"].splitlines()) == 3


def test_a_folder_keeps_the_previous_file_when_a_write_fails(tmp_path, monkeypatch):
    from hubcap.snapshot import _default_store

    store = _default_store(str(tmp_path / "s"))
    store["a/index.jsonl"] = "before"

    def no_replace(*args, **kwargs):
        raise OSError("killed")

    monkeypatch.setattr("os.replace", no_replace)
    with pytest.raises(OSError):
        store["a/index.jsonl"] = "after"
    assert (tmp_path / "s" / "a" / "index.jsonl").read_text() == "before"
