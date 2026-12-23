"""git is run with an argument list, and what goes in that list is checked.

Nothing here uses the network: ``local_github`` has git read ``https://github.com/o/r``
from a repository made in a temporary folder.
"""

import os
import subprocess

import pytest

from hubcap import util
from hubcap.repo_slurp import (
    ResourceNotFound,
    ensure_repo_folder,
    github_repo_mapping,
    wiki_mapping,
)

BRANCH = "dev"
README = "hello\n"
URL = "https://github.com/o/r"


def _run_git(*args, cwd=None):
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com")
    subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def local_github(tmp_path, monkeypatch):
    """Have git read the repository ``o/r`` and its wiki from a temporary folder.

    The working directory is a new empty folder, which is returned.
    """
    server = tmp_path / "server"
    for name in ("r", "r.wiki.git"):
        source = server / "o" / name
        (source / "docs").mkdir(parents=True)
        (source / "README.md").write_text(README)
        (source / "docs" / "a.md").write_text(README)
        _run_git("init", "-q", cwd=source)
        _run_git("add", ".", cwd=source)
        _run_git("commit", "-q", "-m", "first", cwd=source)
        _run_git("branch", BRANCH, cwd=source)
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", f"url.{server.as_uri()}/.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "https://github.com/")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


@pytest.fixture
def no_git(monkeypatch):
    """Fail if git is started at all."""

    def fail(*args, **kwargs):
        raise AssertionError(f"git was started: {args}")

    monkeypatch.setattr(util.subprocess, "check_output", fail)


# --------------------------------------------------------------------------------------
# git()


def test_git_takes_a_command_string(tmp_path):
    folder = tmp_path / "a folder"
    folder.mkdir()
    _run_git("init", "-q", cwd=folder)
    (folder / "a file.txt").write_text(README)
    util.git('add "a file.txt"', work_tree=str(folder))
    status = util.git("status --porcelain", work_tree=str(folder))
    assert status == 'A  "a file.txt"'
    with pytest.warns(UserWarning, match="start your command with 'git '"):
        assert util.git("git --version").startswith("git version")


@pytest.mark.parametrize(
    "command",
    ["--version; touch made", "--version $(touch made)", "--version `touch made`"],
)
def test_git_command_string_is_only_split_into_arguments(
    tmp_path, monkeypatch, command
):
    monkeypatch.chdir(tmp_path)
    util.git(command, suppress_errors=True)
    assert os.listdir(tmp_path) == []


def test_git_errors():
    with pytest.raises(subprocess.CalledProcessError):
        util.git("no-such-command")
    assert util.git("no-such-command", suppress_errors=True) == ""


def test_git_not_installed(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        util.git("--version")
    assert util.git("--version", suppress_errors=True) == ""
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(URL)


# --------------------------------------------------------------------------------------
# Clones


@pytest.mark.parametrize("clone", [util.git_clone, util.git_wiki_clone])
@pytest.mark.parametrize("name", ["plain", "with a space", "it's; touch made"])
def test_clone_into_any_folder_name(local_github, clone, name):
    folder = str(local_github / name)
    assert clone("o/r", folder) == folder
    assert os.listdir(local_github) == [name]
    with open(os.path.join(folder, "README.md")) as f:
        assert f.read() == README


def test_clone_into_a_path_object_or_a_home_folder(local_github, monkeypatch):
    assert util.git_clone("o/r", local_github / "p") == local_github / "p"
    assert (local_github / "p" / "README.md").is_file()
    monkeypatch.setenv("HOME", str(local_github))
    monkeypatch.setenv("USERPROFILE", str(local_github))
    folder = util.git_clone("o/r", os.path.join("~", "h"))
    assert os.path.isfile(os.path.join(folder, "README.md"))
    assert (local_github / "h" / "README.md").is_file()


def test_a_repository_by_its_name_alone(local_github):
    folder = ensure_repo_folder("o/r")
    assert os.path.isfile(os.path.join(folder, "README.md"))
    assert "README.md" in wiki_mapping("o/r")


def test_clone_a_branch(local_github):
    folder = util.git_clone("o/r", str(local_github / "b"), branch=BRANCH)
    assert util.git("rev-parse --abbrev-ref HEAD", work_tree=folder) == BRANCH


@pytest.mark.parametrize("branch", ["x;touch made", "$(touch made)", "`touch made`"])
def test_branch_is_one_argument(local_github, branch):
    with pytest.raises(subprocess.CalledProcessError):
        util.git_clone("o/r", str(local_github / "b"), branch=branch)
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(f"{URL}/tree/{branch}")
    assert not (local_github / "made").exists()


def test_leading_dash_is_refused(no_git, tmp_path):
    folder = str(tmp_path / "f")
    with pytest.raises(ValueError, match="branch"):
        util.git_clone("o/r", folder, branch="--no-checkout")
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(f"{URL}/tree/--no-checkout")
    for clone in (util.git_clone, util.git_wiki_clone):
        with pytest.raises(ValueError, match="folder"):
            clone("o/r", "--bare")
        for repo in ("-o/r", "o/-r", "https://github.com/-o/r"):
            with pytest.raises(ValueError):
                clone(repo, folder)


@pytest.mark.parametrize("branch", [None, BRANCH])
def test_options_end_before_the_url(monkeypatch, branch):
    calls = []
    monkeypatch.setattr(
        util.subprocess,
        "check_output",
        lambda args, **kw: calls.append((args, kw)) or b"",
    )
    util.git_clone("o/r", "f", branch=branch)
    util.git_wiki_clone("o/r", "f")
    (clone_args, _), (wiki_args, _) = calls
    assert clone_args[-3:] == ["--", URL, "f"]
    assert wiki_args[-3:] == ["--", f"{URL}.wiki.git", "f"]
    assert not any(kwargs.get("shell") for _, kwargs in calls)


# --------------------------------------------------------------------------------------
# Repository references


@pytest.mark.parametrize(
    "repo",
    [
        "o/r",
        " o/r/ ",
        "github.com/o/r",
        "www.github.com/o/r",
        "http://github.com/o/r",
        "https://github.com/o/r",
        "https://www.github.com/o/r.git",
        "https://user:token@github.com/o/r",
        "git@github.com:o/r.git",
        "ssh://git@github.com/o/r.git",
        "git://github.com/o/r.git",
        "git+https://github.com/o/r",
        "git+ssh://git@github.com/o/r",
        "org-1@github.com:o/r.git",
        "git@github.com/o/r",
        "HTTPS://GitHub.com/o/r",
        "//github.com/o/r",
    ],
)
def test_github_references_are_accepted(repo):
    assert util.ensure_full_name(repo) == "o/r"


@pytest.mark.parametrize("name", ["o/.github", "o-1/r_2.x", "o_corp/R", "o/r-"])
def test_github_names_are_accepted(name):
    assert util.ensure_full_name(name) == name


@pytest.mark.parametrize(
    "repo",
    [
        "ext::touch made/r",
        "ext::touch made https://github.com/o/r",
        "fd::17/r",
        "fd::17 github.com/o/r",
        "file:///github.com/o/r",
        "file://github.com/o/r",
        "ftp://github.com/o/r",
        "https://example.com/github.com/o/r",
        "https://notgithub.com/o/r",
        "githubXcom/o/r",
        "https://example.com/x@github.com/o/r",
        "https://a b@github.com/o/r",
        "ext::x@github.com/o/r",
        "https://github.com@example.com/o/r",
        "https://github.com:o@example.com/r",
        "o/r;touch made",
        "o/$(touch made)",
        "o/r\nx",
        "o/r?x=1",
        "../r",
        "o/..",
        "o/.",
        "o/",
        "",
    ],
)
def test_other_references_are_refused(no_git, tmp_path, repo):
    with pytest.raises(ValueError):
        util.ensure_full_name(repo)
    for clone in (util.git_clone, util.git_wiki_clone):
        with pytest.raises(ValueError):
            clone(repo, str(tmp_path / "f"))


# --------------------------------------------------------------------------------------
# The path in a GitHub URL


def test_path_of_a_url_is_a_folder_of_the_clone(local_github):
    folder = ensure_repo_folder(f"{URL}/tree/{BRANCH}/docs")
    assert os.listdir(folder) == ["a.md"]


@pytest.mark.parametrize(
    "path", ["{outside}", "../outside", "docs/../../outside", "../clone-2", "link"]
)
def test_path_of_a_url_stays_in_the_clone(local_github, tmp_path, path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / "clone-2").mkdir()

    def clone_with_a_link(repo, folder, branch=None):
        util.git_clone(repo, folder, branch=branch)
        os.symlink(outside, os.path.join(folder, "link"))

    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(
            f"{URL}/tree/{BRANCH}/{path.format(outside=outside)}",
            clone_func=clone_with_a_link,
            local_folder=str(tmp_path / "clone"),
        )


@pytest.mark.parametrize(
    "name, read", [("r", github_repo_mapping), ("r.wiki.git", wiki_mapping)]
)
def test_links_of_a_repository_are_not_followed(local_github, tmp_path, name, read):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "b.md").write_text("outside text")
    source = tmp_path / "server" / "o" / name
    os.symlink(outside / "b.md", source / "link.md")
    os.symlink(outside, source / "folder.md")
    _run_git("add", ".", cwd=source)
    _run_git("commit", "-q", "-m", "links", cwd=source)
    texts = dict(read(URL))
    assert {"README.md", "link.md", "folder.md"} <= set(texts)
    assert not any("outside text" in text for text in texts.values())


def test_clone_function_gets_a_checked_url_and_an_expanded_folder(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    calls = []
    folder = ensure_repo_folder(
        URL, lambda *args: calls.append(args), os.path.join("~", "c")
    )
    assert calls == [(URL, folder)] and folder == os.path.join(str(tmp_path), "c")
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder("https://github.com/-o/r", lambda *args: calls.append(args))
    assert len(calls) == 1


def test_wiki_example(local_github, monkeypatch):
    from hubcap.examples.get_wikis import download_github_wiki

    download_github_wiki("o/r", str(local_github / "wikis"))
    assert (local_github / "wikis" / "o" / "r" / "README.md").is_file()
    with pytest.raises(ValueError):
        download_github_wiki("o/..", str(local_github / "wikis"))


@pytest.mark.parametrize("branch", ["feature/x", "a/b/c"])
@pytest.mark.parametrize("path, listed", [("", "README.md"), ("/docs", "a.md")])
def test_a_branch_with_slashes(local_github, tmp_path, branch, path, listed):
    source = tmp_path / "server" / "o" / "r"
    _run_git("branch", branch, cwd=source)
    _run_git("branch", "docs", cwd=source)  # a branch named as the path is not it
    folder = ensure_repo_folder(f"{URL}/tree/{branch}{path}?tab=readme-ov-file#x")
    assert listed in os.listdir(folder)
    top = os.path.dirname(folder) if path else folder
    assert util.git("rev-parse --abbrev-ref HEAD", work_tree=top) == branch


def test_a_branch_that_is_not_there(local_github):
    with pytest.raises(ResourceNotFound) as error:
        ensure_repo_folder(f"{URL}/tree/no/such/branch")
    assert "no" in error.value.__cause__.cmd  # the plainest reading is the one reported


def test_a_repository_that_is_not_there_is_asked_for_only_twice(monkeypatch):
    commands = []

    def fail(args, env):
        commands.append(args[1])
        raise subprocess.CalledProcessError(128, args)

    monkeypatch.setattr(util.subprocess, "check_output", fail)
    with pytest.raises(ResourceNotFound):
        ensure_repo_folder(f"{URL}/tree/main/a/b/c/d")
    assert commands == ["clone", "ls-remote"]


def test_cloning_asks_no_question(monkeypatch):
    seen = []
    monkeypatch.setenv("KEPT", "yes")
    monkeypatch.delenv("GIT_TERMINAL_PROMPT", raising=False)
    monkeypatch.setattr(
        util.subprocess, "check_output", lambda args, env: seen.append(env) or b""
    )
    util.git_clone("o/r", "f")
    util.git_wiki_clone("o/r", "f")
    util.git("status")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "1")
    util.git_clone("o/r", "f")
    assert [env.get("GIT_TERMINAL_PROMPT") for env in seen] == ["0", "0", None, "1"]
    assert all(env["KEPT"] == "yes" for env in seen)
