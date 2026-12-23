"""The text export of a repository (a local folder and fakes stand in for GitHub)."""

from types import SimpleNamespace

import pytest
from github.Issue import Issue

from hubcap import github_repo_markdown_of, repo_slurp, repo_text_aggregate
from hubcap.repo_slurp import (
    ResourceNotFound,
    ensure_repo_folder,
    github_repo_mapping,
    kv_to_python_aware_markdown,
    repo_files_mapping,
)

FILES = {"README.md": "# Kites\n\nFly them.\n", "kite.py": "def fly():\n    pass\n"}
README_TEXT = "## README.md\n\n# Kites\n\nFly them.\n"
CODE_TEXT = "## kite.py\n\n```python\ndef fly():\n    pass\n\n```\n"


def _write(folder, files=FILES):
    for name, text in files.items():
        (folder / name).write_text(text)


@pytest.fixture
def clones(monkeypatch, tmp_path):
    """Replace the two clone functions; returns the list of calls they got."""
    calls = []

    def git_clone(url, folder, branch=None):
        calls.append(("files", url, branch))
        (tmp_path / "clone").mkdir()
        _write(tmp_path / "clone")
        (tmp_path / "clone" / "docs").mkdir()
        (tmp_path / "clone" / "docs" / "a.md").write_text("on a page")

    def git_wiki_clone(url, folder, *, suppress_errors=False):
        calls.append(("wiki", url))
        (tmp_path / "clone").mkdir()
        (tmp_path / "clone" / "Home.md").write_text("Welcome")

    monkeypatch.setattr(ensure_repo_folder, "__defaults__", (git_clone, None))
    monkeypatch.setattr(repo_slurp, "git_wiki_clone", git_wiki_clone)
    monkeypatch.setattr(
        repo_slurp, "ensure_folder_to_clone_into", lambda _: str(tmp_path / "clone")
    )
    return calls


# --------------------------------------------------------------------------------------
# Each file is formatted once, with real line breaks


def test_each_file_is_formatted_once(tmp_path):
    _write(tmp_path)
    text = repo_text_aggregate(str(tmp_path), kinds=["files"])
    assert README_TEXT in text and CODE_TEXT in text
    assert text.count("## kite.py") == text.count("```python") == 1
    assert "\\n" not in text


def test_the_files_mapping_holds_the_text_of_the_files(tmp_path):
    _write(tmp_path)
    assert dict(github_repo_mapping(str(tmp_path))) == FILES
    formatted = repo_files_mapping(
        str(tmp_path), kv_to_text=kv_to_python_aware_markdown
    )
    assert formatted["kite.py"].startswith(CODE_TEXT)


# --------------------------------------------------------------------------------------
# References and kinds


@pytest.mark.parametrize(
    "repo",
    ["o/r", "github.com/o/r", "//github.com/o/r", "https://github.com/o/r", "github/r"],
)
def test_files_of_a_repository_reference(clones, repo):
    text = github_repo_markdown_of.files(repo)
    assert README_TEXT in text and "on a page" in text
    owner = "github" if repo == "github/r" else "o"
    assert clones == [("files", f"https://github.com/{owner}/r", None)]


@pytest.mark.parametrize("prefix", ["https://", "http://www.", ""])
def test_the_branch_and_folder_of_a_url_are_kept_for_files(clones, prefix):
    text = github_repo_markdown_of.files(f"{prefix}github.com/o/r/tree/dev/docs")
    assert "## a.md\n\non a page\n" in text and "Kites" not in text
    assert clones == [("files", "https://github.com/o/r", "dev")]


@pytest.mark.parametrize("repo", ["o/r", "https://github.com/o/r/tree/dev/docs"])
def test_wikis(clones, repo):
    assert "## Home.md\n\nWelcome\n" in github_repo_markdown_of.wikis(repo)
    assert clones == [("wiki", "https://github.com/o/r")]


@pytest.mark.parametrize(
    "repo",
    [
        "nowhere",
        "a/b/c",
        "/abs/r",
        "//abs/r",
        "~/r",
        "-o/r",
        "https://example.com/o/r",
        "https://notgithub.com/o/r",
    ],
)
def test_what_names_no_repository_is_refused(clones, repo):
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(repo)
    with pytest.raises(ValueError):  # what some of these raised before
        ensure_repo_folder(repo)
    assert repo_slurp.wiki_mapping(repo, default={}) == {}
    assert clones == []


def test_a_local_file_is_not_a_repository(clones, tmp_path, monkeypatch):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder("pkg/a.py")
    with pytest.raises(ResourceNotFound):
        repo_slurp.wiki_mapping("pkg/a.py")
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(tmp_path / "missing")
    assert clones == []


@pytest.fixture
def github_items(monkeypatch):
    """Replace RepoReader by one with an issue, a pull request and a discussion."""

    def issue(title, body, comments=(), kind="issues"):
        # As in GitHub's list, which has no pull_request for an issue. The
        # requester cannot ask, so reading what the list leaves out fails.
        listed = {
            "url": "https://api.github.com/repos/o/r/issues/1",
            "html_url": f"https://github.com/o/pull/{kind}/1",
            "title": title,
            "body": body,
            "comments": len(comments),
        }
        issue = Issue(SimpleNamespace(is_not_lazy=False), {}, listed, completed=False)
        issue.get_comments = lambda: [SimpleNamespace(body=c) for c in comments]
        return issue

    items = {
        "issues": {
            2: issue("Torn", "# Where\n\nThe tail.", ["Mine too", None]),
            3: issue("No text", None),
            4: issue("A pull request", "diff", kind="pull"),
        },
        "discussions": {5: {"title": "Wind", "body": "How much?", "comments": []}},
    }
    seen = []
    monkeypatch.setattr(repo_slurp, "RepoReader", lambda url: seen.append(url) or items)
    return seen


@pytest.mark.parametrize("repo", ["o/r", "https://github.com/o/r/tree/dev"])
def test_issues_and_discussions(github_items, repo):
    issues = github_repo_markdown_of.issues(repo)
    assert "## Issue 2: Torn\n\n### Where\n\nThe tail.\n" in issues
    assert "### Comment 1\n\nMine too\n" in issues and "## Issue 3: No text" in issues
    assert "pull request" not in issues
    discussions = repo_text_aggregate(repo, kinds="discussions")
    assert "## Discussion 5: Wind\n\nHow much?\n" in discussions
    assert github_items == ["https://github.com/o/r"] * 2


def test_an_unknown_kind_names_the_known_ones():
    with pytest.raises(ValueError, match="files.*wiki.*discussions.*issues"):
        github_repo_mapping("o/r", kind="stars")


# --------------------------------------------------------------------------------------
# References that are not a text, or not a repository


def test_no_kind_takes_a_local_file_for_a_repository(
    clones, github_items, tmp_path, monkeypatch
):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("")
    monkeypatch.chdir(tmp_path)
    for kind in ("files", "issues", "discussions"):
        with pytest.raises(ResourceNotFound, match="pkg/a.py"):
            github_repo_mapping("pkg/a.py", kind=kind)
    assert github_repo_mapping("pkg/a.py", kind="wiki") == {}  # as for any other
    assert clones == [] and github_items == []


@pytest.mark.parametrize("kind", ["files", "wiki"])
def test_a_folder_may_be_a_path(tmp_path, kind):
    _write(tmp_path)
    assert github_repo_mapping(tmp_path, kind=kind)["README.md"] == FILES["README.md"]


def test_a_repository_object(clones, tmp_path):
    from github.Repository import Repository

    repo = Repository(
        SimpleNamespace(is_not_lazy=False), {}, {"full_name": "o/r"}, completed=False
    )
    assert "kite.py" in github_repo_mapping(repo)
    (tmp_path / "clone").rename(tmp_path / "files")
    assert "Home.md" in github_repo_mapping(repo, kind="wiki")
    assert clones == [
        ("files", "https://github.com/o/r", None),
        ("wiki", "https://github.com/o/r"),
    ]


@pytest.mark.parametrize("kinds", [("files", "wiki"), ("wiki", "files")])
def test_the_files_of_a_local_folder_are_listed_once(tmp_path, kinds):
    _write(tmp_path)
    (tmp_path / "docsrc").mkdir()
    (tmp_path / "docsrc" / "b.md").write_text("only a wiki has it")
    text = repo_text_aggregate(tmp_path, kinds=kinds).replace("\\", "/")  # Windows
    for name in ("README.md", "kite.py", "docsrc/b.md"):
        assert text.count(f"## {name}\n") == 1


def test_a_file_that_holds_a_code_fence_stays_in_its_own():
    code = 'def fly():\n    """\n    ````\n    x\n    ````\n    """'
    text = kv_to_python_aware_markdown("kite.py", code)
    assert text == f"## kite.py\n\n`````python\n{code}\n`````\n\n\n"


def test_a_notebook_cell_that_holds_a_code_fence_stays_in_its_own():
    nbformat = pytest.importorskip("nbformat")
    cell = nbformat.v4.new_code_cell("s = '''\n```\na\n```\n'''")
    cell.outputs = [nbformat.v4.new_output("stream", text="```\nb\n```")]
    notebook = nbformat.writes(nbformat.v4.new_notebook(cells=[cell]))
    text = repo_slurp.notebook_to_markdown(notebook)
    assert text.count("````python\n") == 1 and text.count("````") == 4


def test_a_mapping_of_the_callers_own_is_not_touched(tmp_path):
    asked = []

    def mapping_of(repo, *, kind):
        return [("README.md", kind)]  # not even a mapping

    text = repo_text_aggregate(
        str(tmp_path),
        kinds=("files", "wiki"),
        github_repo_mapping=mapping_of,
        text_from_mapping=lambda pairs: asked.append(pairs) or str(pairs),
    )
    assert asked == [[("README.md", "files")], [("README.md", "wiki")]]
    assert "files" in text and "wiki" in text
