"""The text export of a repository (a local folder and fakes stand in for GitHub)."""

from types import SimpleNamespace

import pytest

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
    "repo", ["o/r", "github.com/o/r", "https://github.com/o/r", "github/r"]
)
def test_files_of_a_repository_reference(clones, repo):
    text = github_repo_markdown_of.files(repo)
    assert README_TEXT in text and "on a page" in text
    owner = "github" if repo == "github/r" else "o"
    assert clones == [("files", f"https://github.com/{owner}/r", None)]


def test_the_branch_and_folder_of_a_url_are_kept_for_files(clones):
    text = github_repo_markdown_of.files("https://github.com/o/r/tree/dev/docs")
    assert "## a.md\n\non a page\n" in text and "Kites" not in text
    assert clones == [("files", "https://github.com/o/r", "dev")]


@pytest.mark.parametrize("repo", ["o/r", "https://github.com/o/r/tree/dev/docs"])
def test_wikis(clones, repo):
    assert "## Home.md\n\nWelcome\n" in github_repo_markdown_of.wikis(repo)
    assert clones == [("wiki", "https://github.com/o/r")]


@pytest.mark.parametrize(
    "repo", ["nowhere", "a/b/c", "https://example.com/o/r", "https://notgithub.com/o/r"]
)
def test_what_names_no_repository_is_refused(clones, repo):
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(repo)
    assert clones == []


@pytest.fixture
def github_items(monkeypatch):
    """Replace RepoReader by one with an issue, a pull request and a discussion."""

    def issue(title, body, comments=(), pull_request=None):
        return SimpleNamespace(
            title=title,
            body=body,
            comments=len(comments),
            pull_request=pull_request,
            get_comments=lambda: [SimpleNamespace(body=c) for c in comments],
        )

    items = {
        "issues": {
            2: issue("Torn", "# Where\n\nThe tail.", ["Mine too", None]),
            3: issue("No text", None),
            4: issue("A pull request", "diff", pull_request=object()),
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
