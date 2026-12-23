"""Names that become local paths stay in the folder they are meant for.

Offline: the notebooks and folders are invented and live in `tmp_path`.
"""

import base64
import json

import pytest

from hubcap import casting
from hubcap.casting import _find_project_by_name
from hubcap.snapshot import snapshot_github
from hubcap.tools import notebook_to_markdown

DATA = b"demo image"


def _notebook(path, *, attachment=None, output_name=None, raw=None):
    """Write a notebook with an attachment, a named output image, or only a raw cell."""
    encoded = base64.b64encode(DATA).decode()
    cells = [{"cell_type": "markdown", "metadata": {}, "source": "# Title"}]
    if raw:
        cells = [{"cell_type": "raw", "metadata": {}, "source": raw}]
    if attachment:
        cells[0]["source"] += f"\n![pic](attachment:{attachment})"
        cells[0]["attachments"] = {attachment: {"image/png": encoded}}
    if output_name:
        output = {
            "output_type": "display_data",
            "data": {"image/png": encoded},
            "metadata": {"filename": output_name},
        }
        cells.append(
            {
                "cell_type": "code",
                "metadata": {},
                "source": "show()",
                "execution_count": 1,
                "outputs": [output],
            }
        )
    path.write_text(
        json.dumps({"cells": cells, "metadata": {}, "nbformat": 4, "nbformat_minor": 4})
    )
    return path


@pytest.fixture
def convert(tmp_path):
    """Convert a notebook into tmp_path/a/out; gives the files written there and around."""
    pytest.importorskip("nbconvert")

    def run(*, image_relative_dir="images", **names):
        source = tmp_path / "source"
        source.mkdir()
        notebook = _notebook(source / "demo.ipynb", **names)
        out = tmp_path / "a" / "out"
        notebook_to_markdown(
            str(notebook), str(out), image_relative_dir=image_relative_dir
        )

    def written():
        source = tmp_path / "source"
        return {
            p.relative_to(tmp_path).as_posix()
            for p in tmp_path.rglob("*")
            if p.is_file() and source not in p.parents
        }

    run.written = written
    return run


def test_images_and_attachments_are_saved_beside_the_markdown(convert):
    convert(attachment="pic.png")
    assert "a/out/demo.md" in convert.written()
    assert any(name.endswith("pic.png") for name in convert.written())


def test_named_output_is_saved_in_the_image_folder(convert):
    convert(output_name="plot.png")
    assert any(name.endswith("plot.png") for name in convert.written())


@pytest.mark.parametrize("kind", ["attachment", "output_name"])
@pytest.mark.parametrize(
    "name",
    [
        "../pic.png",
        "../../../pic.png",
        "ABSOLUTE",
        ".hidden",
        ".git/config",
        "sub/pic.png",
    ],
)
def test_only_plain_names_in_the_folder_are_written(convert, tmp_path, kind, name):
    if name == "ABSOLUTE":
        name = str(tmp_path / "pic.png")
    try:
        convert(**{kind: name})
    except ValueError as error:
        assert "plain names" in str(error) and convert.written() == set()
    else:  # recent versions of nbconvert keep only the last part of a name
        folder, _, last = name.replace("\\", "/").rpartition("/")
        written = convert.written() - {"a/out/demo.md"}
        assert folder and all(
            p.startswith("a/out/images/") and p.count("/") == 3 and last in p
            for p in written
        )


def test_no_file_is_written_unless_every_name_is_plain(convert):
    with pytest.raises(ValueError, match="plain names"):
        convert(attachment="good.png", output_name=".bad.png")
    assert convert.written() == set()


def test_a_name_that_is_a_folder_is_refused(convert, tmp_path):
    (tmp_path / "a" / "out" / "images" / "plot.png").mkdir(parents=True)
    with pytest.raises(ValueError, match="plain names"):
        convert(attachment="good.png", output_name="plot.png")
    assert convert.written() == set()


def test_converted_text_is_never_taken_for_a_path(tmp_path):
    pytest.importorskip("nbconvert")
    other = tmp_path / "other.md"
    other.write_text("other [text](a.md)")
    notebook = _notebook(tmp_path / "demo.ipynb", raw=str(other))
    out = tmp_path / "out"
    text = notebook_to_markdown(str(notebook), str(out), "o/r/main")
    assert text.strip() == str(other)
    assert other.read_text() == "other [text](a.md)"


def test_templates_do_not_come_from_the_current_folder(tmp_path, monkeypatch):
    pytest.importorskip("nbconvert")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "markdown").mkdir()
    (tmp_path / "markdown" / "index.md.j2").write_text("local template")
    notebook = _notebook(tmp_path / "demo.ipynb")
    text, _ = notebook_to_markdown(str(notebook))
    assert "# Title" in text and "local template" not in text


def test_a_link_out_of_the_folder_is_not_followed(convert, tmp_path):
    outside = tmp_path / "outside.png"
    images = tmp_path / "a" / "out" / "images"
    images.mkdir(parents=True)
    try:
        (images / "plot.png").symlink_to(outside)
    except OSError:
        pytest.skip("no symbolic links here")
    with pytest.raises(ValueError, match="plain names"):
        convert(output_name="plot.png")
    assert not outside.exists()


@pytest.mark.parametrize("link", ["images", "demo.md"])
def test_a_link_in_the_output_folder_is_not_followed(convert, tmp_path, link):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "kept.md").write_text("kept")
    out = tmp_path / "a" / "out"
    out.mkdir(parents=True)
    try:
        (out / link).symlink_to(elsewhere / ("" if link == "images" else "kept.md"))
    except OSError:
        pytest.skip("no symbolic links here")
    with pytest.raises(ValueError, match="symbolic link|plain names"):
        convert(output_name="plot.png")
    assert [p.name for p in elsewhere.iterdir()] == ["kept.md"]
    assert (elsewhere / "kept.md").read_text() == "kept"


def test_names_that_differ_only_by_case_are_refused(convert):
    with pytest.raises(ValueError, match="letter case"):
        convert(attachment="plot.png", output_name="PLOT.png")
    assert convert.written() == set()


@pytest.mark.parametrize("image_relative_dir", ["", "x/y", "../imgs"])
def test_the_caller_chooses_the_image_folder(convert, tmp_path, image_relative_dir):
    convert(output_name="plot.png", image_relative_dir=image_relative_dir)
    assert (tmp_path / "a" / "out" / image_relative_dir / "plot.png").is_file()


def test_a_project_is_a_folder_right_under_a_root(tmp_path, monkeypatch):
    root = tmp_path / "parent" / "root"
    for folder in (root / "proj", root / "group" / "nested", root.parent, root):
        (folder / ".git").mkdir(parents=True)
    monkeypatch.setattr(casting, "get_project_roots", lambda: [str(root)])
    monkeypatch.setattr(casting, "_project_folder_cache", {})
    assert _find_project_by_name("proj") == str(root / "proj")
    for name in ("", ".", "..", "group/nested", "proj/..", "proj/", str(root / "proj")):
        assert _find_project_by_name(name) is None


class _Client:
    """A client with one issue in every repository."""

    def repos(self, org):
        return [f"{org}/r"]

    def issues(self, repo, since):
        yield {"number": 1, "title": "T", "updated_at": "2026-01-01T00:00:00Z"}

    def comments(self, repo, issue):
        return []

    def discussions(self, repo, since):
        return []


def test_snapshot_targets_are_repository_names():
    store = {}
    snapshot_github(["https://github.com/o/r", "p"], store=store, client=_Client())
    assert {"o/r/issues/1.md", "p/r/issues/1.md"} <= set(store)

    store = {}
    with pytest.raises(ValueError, match="full name"):
        snapshot_github([".."], store=store, client=_Client())
    for target in ("../r", "o/..", "o/r/../../x", "/r"):
        with pytest.raises(ValueError, match="full name"):
            snapshot_github([target], store=store, client=_Client())
    assert store == {}
