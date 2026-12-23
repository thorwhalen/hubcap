"""The files of a branch are read from that branch (a fake GitHub, no network)."""

from types import SimpleNamespace

import pytest
from github import UnknownObjectException

from hubcap import base

FILES = {
    "main": {"README.md": b"main readme"},
    "dev": {"README.md": b"dev readme", "docs/new.md": b"only on dev"},
}


class FakeRepository(base.Repository):
    """Answers as GitHub does: from the default branch when no ref is given."""

    def __init__(self):
        pass

    def __repr__(self):
        return "FakeRepository()"

    def get_branches(self):
        return [SimpleNamespace(name=name) for name in FILES]

    def get_contents(self, path, ref="main"):
        files, path = FILES[ref], path.strip("/")
        if path in files:
            return SimpleNamespace(decoded_content=files[path])
        prefix = f"{path}/" if path else ""
        inside = [f[len(prefix) :] for f in files if f.startswith(prefix)]
        if not inside:
            raise UnknownObjectException(404, {"message": "Not Found"}, {})
        kinds = {f.split("/")[0]: "dir" if "/" in f else "file" for f in inside}
        return [SimpleNamespace(name=n, type=kind) for n, kind in kinds.items()]


@pytest.mark.parametrize("branch", list(FILES))
def test_a_file_is_read_from_its_branch(branch):
    files = base.Branches(FakeRepository())[branch]
    assert files["/README.md"] == FILES[branch]["README.md"]


def test_a_folder_that_is_only_on_the_branch():
    files = base.Branches(FakeRepository())["dev"]
    assert list(files) == ["/README.md", "/docs/"]
    docs = files["/docs/"]
    assert {k: docs[k] for k in docs} == {"/docs/new.md": b"only on dev"}
