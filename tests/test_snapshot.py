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


def _index_keys(store):
    return {json.loads(line)["key"] for line in store["index.jsonl"].splitlines()}


ALL_KEYS = {"org/a/issues/1", "org/a/pulls/2", "org/a/discussions/3"}


@pytest.mark.parametrize("first", ["issues", "pulls"])
def test_a_run_of_one_kind_does_not_hide_the_others(first):
    store, client = {}, FakeClient()
    snapshot_github(["org/a"], store=store, client=client, kinds=(first,))
    counts = snapshot_github(["org/a"], store=store, client=client)
    assert _index_keys(store) == ALL_KEYS
    other = {"issues": "pulls", "pulls": "issues"}[first]
    assert counts[other] == 1


@pytest.mark.parametrize("first", [("issues",), ("pulls",), ("issues", "pulls", "discussions")])
def test_a_state_with_one_mark_for_both_kinds_is_not_trusted(first):
    class CountingClient(FakeClient):
        commented = ()

        def comments(self, repo, item):
            self.commented += (item["number"],)
            return super().comments(repo, item)

    store = {}
    snapshot_github(["org/a"], store=store, client=FakeClient(), kinds=first)
    marks = json.loads(store[".state.json"])  # as written before each kind had its mark
    marks["org/a"].pop("pulls")
    marks["org/a"]["issues"] = "2026-01-02T00:00:00Z"
    store[".state.json"] = json.dumps(marks)

    client = CountingClient()
    snapshot_github(["org/a"], store=store, client=client)
    assert _index_keys(store) == ALL_KEYS
    # what is held and older than the mark is not asked for again
    assert (1 in client.commented) == ("issues" not in first)
    snapshot_github(["org/a"], store=store, client=client)
    assert client.issue_calls == ["", "2026-01-02T00:00:00Z"]


def test_an_item_changed_since_is_written_again_while_another_kind_catches_up():
    store, client = {}, FakeClient()
    snapshot_github(["org/a"], store=store, client=client, kinds=("issues",))
    client.items[0].update(title="changed", updated_at="2026-01-05T00:00:00Z")
    snapshot_github(["org/a"], store=store, client=client)
    assert "changed" in store["org/a/issues/1.md"]
    assert "org/a/pulls/2.md" in store


@pytest.mark.parametrize("folder", [False, True])
def test_items_missing_from_the_index_are_added_without_fetching(folder, tmp_path):
    from hubcap.snapshot import _default_store

    store = _default_store(str(tmp_path / "s")) if folder else {}
    snapshot_github(["org/a"], store=store, client=FakeClient())
    before = {json.loads(line)["key"]: line for line in store["index.jsonl"].splitlines()}
    store["index.jsonl"] = before["org/a/pulls/2"] + "\n"
    counts = snapshot_github(["org/a"], store=store, client=FakeClient())
    assert counts == {"issues": 0, "pulls": 0, "discussions": 0}
    after = {json.loads(line)["key"]: line for line in store["index.jsonl"].splitlines()}
    assert after == before
    assert len(store["raw.jsonl"].splitlines()) == 3


def test_files_cut_short_do_not_stop_a_run():
    store = {}
    snapshot_github(["org/a"], store=store, client=FakeClient())
    store["index.jsonl"] = store["index.jsonl"][:-20]
    snapshot_github(["org/a"], store=store, client=FakeClient())
    assert _index_keys(store) == ALL_KEYS

    store[".state.json"] = store[".state.json"][:-20]
    with pytest.warns(UserWarning, match="state.json"):
        counts = snapshot_github(["org/a"], store=store, client=FakeClient())
    assert counts == {"issues": 1, "pulls": 1, "discussions": 1}
    snapshot_github(["org/a"], store=store, client=FakeClient())  # the state is whole again


def test_the_index_is_written_once_per_run():
    class Counting(dict):
        n = 0

        def __setitem__(self, key, value):
            self.n += key == "index.jsonl"
            super().__setitem__(key, value)

    store = Counting()
    snapshot_github(["org/a", "org/b", "org/c"], store=store, client=FakeClient())
    assert store.n == 1 and len(_index_keys(store)) == 9


class FailingOn(FakeClient):
    """Stops at the repository ``org/b``."""

    def __init__(self, error):
        super().__init__()
        self.error = error

    def issues(self, repo, since):
        if repo == "org/b":
            raise self.error
        return super().issues(repo, since)


def _change_first_item(client):
    client.items[0].update(title="changed", updated_at="2026-01-05T00:00:00Z")
    return client


def test_the_index_follows_an_item_that_changed_before_a_run_was_killed():
    store = {}
    snapshot_github(["org/a"], store=store, client=FakeClient())
    before = store["index.jsonl"]
    client = _change_first_item(FailingOn(RuntimeError("rate limit")))
    with pytest.raises(RuntimeError):
        snapshot_github(["org/a", "org/b"], store=store, client=client)
    assert "changed" in store["index.jsonl"]  # a failing repository does not hold the others back
    store["index.jsonl"] = before  # what a killed run leaves
    snapshot_github(["org/a"], store=store, client=_change_first_item(FakeClient()))
    assert "changed" in store["index.jsonl"] and "changed" in store["raw.jsonl"]


def test_a_comment_in_the_second_of_a_mark_is_not_hidden_by_the_mark_of_another_kind():
    class Inclusive(FakeClient):  # as GitHub is
        nits = 1

        def issues(self, repo, since):
            return [i for i in self.items if i["updated_at"] >= since]

        def comments(self, repo, item):
            return super().comments(repo, item) * self.nits

    store, client = {}, Inclusive()
    snapshot_github(["org/a"], store=store, client=client)
    client.nits = 2
    _change_first_item(client)
    snapshot_github(["org/a"], store=store, client=client, kinds=("issues",))
    snapshot_github(["org/a"], store=store, client=client)
    assert store["org/a/pulls/2.md"].count("nit") == 2


def test_a_discussion_updated_in_the_second_of_the_mark_is_read_again():
    from hubcap.snapshot import GithubClient

    nodes = [{"number": n, "updatedAt": f"2026-01-0{n}T00:00:00Z",
              "comments": {"nodes": [], "pageInfo": {"hasNextPage": False}}} for n in (3, 2, 1)]
    client = GithubClient("no-token")
    client._graphql = lambda query, **kw: {"repository": {"discussions": {
        "nodes": nodes, "pageInfo": {"hasNextPage": False}}}}
    assert [d["number"] for d in client.discussions("org/a", "2026-01-02T00:00:00Z")] == [3, 2]
