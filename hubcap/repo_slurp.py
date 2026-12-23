"""Tools to slurp a repo's information"""

# TODO: This module is a bit of a mess. It should be cleaned up and reorganized.
#  It should also be tested.
#  There's some light caching functionality for files and wiki
#  (via explicitly giving a folder as the repo) but it is not consistent.
#  Better use graze, or something like it, for cachine.
#  What we'd want is to be able to just speak the language of urls, and let the module
#  take care of caching what it clones (or in the case of discussions, downloads)

import os
import re
from typing import Union, Literal, get_args
from collections.abc import Mapping
from hubcap.util import (
    branch_and_path_candidates,
    ensure_folder_to_clone_into,
    git_clone,
    git_wiki_clone,
    is_within,
    remote_branches,
    split_repo_reference,
)
from hubcap.base import (
    InvalidRepoReference,
    NotSet,
    RepoReader,
    ResourceNotFound,
)


# -------------------------------------------------------------------------------------
# markdown utils

from typing import KT, VT
from collections.abc import Callable, Iterable

KvToText = Callable[[KT, VT], str]


def _fenced(text: str, language: str = "") -> str:
    """``text`` as a code block, whose fence is longer than any run of backticks in it.

    >>> _fenced("x = 1", "python")
    '```python\\nx = 1\\n```'
    >>> print(_fenced("```\\na\\n```"))
    ````
    ```
    a
    ```
    ````
    """
    longest = max(map(len, re.findall("`{3,}", text)), default=2)
    fence = "`" * (longest + 1)
    return f"{fence}{language}\n{text}\n{fence}"


def kv_to_python_aware_markdown(k, v) -> str:
    r"""Puts .py content in a code block, and returns a markdown formatted string.

    >>> kv_to_python_aware_markdown("a.py", "x = 1")
    '## a.py\n\n```python\nx = 1\n```\n\n\n'
    """
    if k.endswith(".py"):
        # if it's a python file, we'll put it in a code block
        v = _fenced(v, "python") + "\n"
    return f"## {k}\n\n{v}\n\n"


def _text_segments_from_mapping(
    store, kv_to_text: KvToText = kv_to_python_aware_markdown
) -> Iterable[str]:
    """
    Generates text segments from a given store (mapping) using a formatting function.

    Args:
        store (dict): A mapping with string keys and values.
        kv_to_text (callable): A function that takes a key and value and returns a formatted string.

    Yields:
        str: Text for each kv item
    """
    for key, value in store.items():
        if value is not None:  # None values are skipped (can use None as sentinel)
            yield kv_to_text(key, value)


def text_from_mapping(
    mapping: Mapping, kv_to_text: KvToText = kv_to_python_aware_markdown
):
    """
    Creates a string from a given mapping with string keys and values using a formatting function.

    Args:
        mapping (dict): A mapping with string keys and values.
        kv_to_text (callable): Function that takes a key and value and returns a string.

    Returns:
        str: A string aggregate of the values of the mapping.

    Example:
    >>> example_mapping = {
    ...     "apple.txt": "Crumble",
    ...     "tit.md": "For tat.",
    ...     "state.cfg": "Of the art."
    ... }
    >>> example_kv_to_text = lambda k, v: f"## {k}\\n```\\n{v}\\n```"
    >>> print(text_from_mapping(example_mapping, example_kv_to_text))
    ## apple.txt
    ```
    Crumble
    ```
    ## tit.md
    ```
    For tat.
    ```
    ## state.cfg
    ```
    Of the art.
    ```
    """
    return "\n".join(_text_segments_from_mapping(mapping, kv_to_text))


def add_offset_to_headers(markdown_text: str, offset: int = 0) -> str:
    r"""
    Returns the same text but where the (markdown) headers have been offset by `offset`.

    It works by adding `offset` number of '#' to the start of each header line.

    If the offset causes a header level to become zero or negative, it is ignored (remains the same).

    Comments (lines starting with '#') in code blocks are not affected by the offset.

    >>> add_offset_to_headers("## Header 1\n\n### Header 2\n\n#### Header 3", 1)
    '### Header 1\n\n#### Header 2\n\n##### Header 3'
    >>> add_offset_to_headers("## Header 1\n\n### Header 2\n\n#### Header 3", -1)
    '# Header 1\n\n## Header 2\n\n### Header 3'

    Note that comments in code blocks are not affected:

    >>> add_offset_to_headers("```\n# Not a header\n```", 1)
    '```\n# Not a header\n```'

    >>> add_offset_to_headers("## Header 1\n\n```\n# Not a header\n```\n\n### Header 2", 1)
    '### Header 1\n\n```\n# Not a header\n```\n\n#### Header 2'
    """

    def offset_header_line(line: str):
        if line.startswith("#"):
            header_level = line.count("#", 0, line.find(" "))
            new_level = header_level + offset
            if new_level > 0:
                return "#" * new_level + line[header_level:]
            else:
                return line
        return line

    in_code_block = False

    def _result_lines():
        nonlocal in_code_block
        for line in markdown_text.split("\n"):
            if line.startswith("```"):
                in_code_block = not in_code_block
                yield line
            elif in_code_block:
                yield line
            else:
                yield offset_header_line(line)

    return "\n".join(_result_lines())


def _ensure_callable_processor(processor, if_true=lambda x: x, if_false=lambda x: None):
    """
    Ensures that the given processor is a callable. If the processor is a boolean,
    it returns a default callable based on the boolean value.

    Args:
        processor (bool or callable): The processor to ensure is callable.
        if_true (callable): The callable to use if the processor is True.
        if_false (callable): The callable to use if the processor is False.

    Returns:
        callable: The ensured callable processor.

    Raises:
        ValueError: If the processor is neither a boolean nor a callable.

    Examples:
        >>> _ensure_callable_processor(True)("test")
        'test'

        >>> _ensure_callable_processor(False)("test")

        >>> _ensure_callable_processor(lambda x: x.upper())("test")
        'TEST'

        >>> _ensure_callable_processor("not callable")
        Traceback (most recent call last):
            ...
        ValueError: not callable is not a callable
    """
    if processor is True:
        return if_true
    elif processor is False:
        return if_false
    elif callable(processor):
        return processor
    else:
        raise ValueError(f"{processor} is not a callable")


def _markdown_lines(notebook, process_code, process_markdown, process_output):
    """Helper function to yield markdown lines from a notebook."""
    process_code = _ensure_callable_processor(process_code)
    process_markdown = _ensure_callable_processor(process_markdown)
    process_output = _ensure_callable_processor(process_output)

    for cell in notebook.cells:
        if cell.cell_type == "markdown":
            processed = process_markdown(cell.source)
            if processed is not None:
                yield processed
        elif cell.cell_type == "code":
            processed_code = process_code(cell.source)
            if processed_code is not None:
                yield _fenced(processed_code, "python")
            for output in cell.get("outputs", []):
                if output.output_type == "stream":
                    text = output.text
                elif output.output_type == "error":
                    text = "".join(output.traceback)
                elif output.output_type == "execute_result":
                    text = output.data.get("text/plain", "")
                else:
                    continue
                processed_output = process_output(text)
                if processed_output is not None:
                    yield _fenced(processed_output)


# TODO: Move to markdown utils module or package
# TODO: Write a few useful process_* functions to get useful markdown from code and output cells
#   For example, not including traceback in error outputs, or only including the last line of
#   output cells -- or not including scrap sections of code cells.
def notebook_to_markdown(
    notebook: str | bytes,
    *,
    process_code=True,
    process_markdown=True,
    process_output=True,
    encoding="utf-8",
):
    """
    Transforms a Jupyter notebook into a markdown string with control over cell processing.

    Args:
        notebook: Path to (or bytes or str contents of) the Jupyter notebook.
        process_code (bool or callable): Whether to include code cells or a callable to process them.
                                         Default is True.
        process_markdown (bool or callable): Whether to include markdown cells or a callable to process them.
                                             Default is True.
        process_output (bool or callable): Whether to include the output of code cells or a callable to process them.
                                           Default is True.

    Returns:
        str: The notebook content as a markdown string.
    """
    import nbformat
    import io

    # Make a notebook object
    if os.path.isfile(notebook):
        with open(notebook, encoding=encoding) as f:
            notebook = nbformat.read(f, as_version=4)
    if isinstance(notebook, (bytes, str)):
        if isinstance(notebook, str):
            notebook = io.StringIO(notebook)
        elif isinstance(notebook, bytes):
            notebook = io.BytesIO(notebook)
        else:
            raise ValueError(f"Unsupported type for notebook: {type(notebook)}")
        notebook = nbformat.read(notebook, as_version=4)
    else:
        assert isinstance(notebook, nbformat.NotebookNode)

    return "\n\n".join(
        filter(
            None,
            _markdown_lines(notebook, process_code, process_markdown, process_output),
        )
    )


# -------------------------------------------------------------------------------------
# github_repo_text_aggregate

import tempfile
from typing import Optional
from functools import partial
from subprocess import CalledProcessError
from dol import TextFiles, wrap_kvs, filt_iter, Files

DirPathString = str


def _is_local_git_repo(repo: str):
    return os.path.isdir(repo) and os.path.isdir(os.path.join(repo, ".git"))


def _is_local_folder(repo) -> bool:
    return isinstance(repo, (str, os.PathLike)) and os.path.isdir(repo)


def _split_github_reference(repo) -> tuple[str, str | None, str | None]:
    """:func:`split_repo_reference`, that refuses an existing local file, whatever its name."""
    try:
        if isinstance(repo, (str, os.PathLike)) and os.path.exists(repo):
            if not os.path.isdir(repo):
                raise ValueError(f"This is a file: {repo}")
        return split_repo_reference(repo)
    except ValueError as e:
        raise InvalidRepoReference(
            f"Neither a local folder nor a GitHub repository: {repo}"
        ) from e


def ensure_repo_folder(
    repo: str, clone_func=git_clone, local_folder: DirPathString | None = None
) -> DirPathString:
    """Returns a local repo folder.
    Either the input repo is already a local "git" folder (which we return as is),
    or a temporary folder to clone the repo into is returned.

    The repo can be ``owner/repo`` or a GitHub URL. A local folder of that name wins; so a
    relative path of two parts that does not exist is looked for on GitHub.

    If the repo is a GitHub URL with a branch and/or path specification,
    (e.g., https://github.com/user/repo/tree/branch/path), the function will:
    - Clone the specified branch (its name may have slashes)
    - Return the path to the subfolder if a path is specified
    """
    if _is_local_folder(repo):
        return repo

    base_repo_url, branch, path = _split_github_reference(repo)
    local_folder = ensure_folder_to_clone_into(local_folder)

    try:
        # Clone with branch if specified
        if branch:
            path = _clone_branch(clone_func, base_repo_url, local_folder, branch, path)
        else:
            clone_func(base_repo_url, local_folder)

        # If a path was specified, return the subfolder
        if path:
            subfolder = os.path.join(local_folder, path)
            if not os.path.isdir(subfolder) or not is_within(subfolder, local_folder):
                raise ResourceNotFound(
                    f"Path '{path}' not found in cloned repository at {local_folder}"
                )
            return subfolder

        return local_folder
    except (CalledProcessError, FileNotFoundError, ValueError) as e:
        raise ResourceNotFound(
            f"Couldn't find a (or error cloning with {clone_func}) a resource at {repo}"
        ) from e


def _clone_branch(clone_func, url, folder, branch, path) -> str | None:
    """Clone the branch that ``/tree/<branch>/<path>`` names; returns what is left of the path."""
    try:
        clone_func(url, folder, branch=branch)
        return path
    except CalledProcessError:  # no such branch, maybe: ask once which there are
        longer = branch_and_path_candidates(branch, path)[1:]
        there = remote_branches(url) if longer else ()
        if branch in there or not (found := [c for c in longer if c[0] in there]):
            raise
    name, rest = found[0]
    clone_func(url, folder, branch=name)
    return rest


def _decode_to_text_or_skip(obj, log_error_function=False):
    try:
        return obj.decode("utf-8")
    except UnicodeDecodeError:
        if log_error_function:
            # if log_error_function
            print(f"Error decoding {obj}")
        return None  # Note: None values will be skipped in text_from_mapping


def all_decodable_text_folder_to_mapping(folder):
    """A folder_to_mapping function that takes"""
    return wrap_kvs(Files(folder), value_decoder=_decode_to_text_or_skip)


def key_filtered_text_files(folder, key_pattern):
    return filt_iter(TextFiles(folder), filt=re.compile(key_pattern).search)


_pattern_for_python_and_markdown_files = r".*\.(py|md)$"

_filtered_py_and_md_files = partial(
    key_filtered_text_files, key_pattern=_pattern_for_python_and_markdown_files
)


def _does_not_start_with_docsrc_or_setup(key: KT):
    return not key.startswith("docsrc/") and not key.startswith("setup.")


# TODO: A lot more can be done to parametrize the construction of a discussion text
#   if and when more format flexibility is needed (for example, to enable parsing
#  (text-back-to-json) or a nicer text rendering of the discussion)
#  For formatting, may want to detect headers in content and modify according to
#  header_level.
def __discussion_json_to_text_segments(
    d: dict, header_level=2, offset_headers=True
) -> Iterable[str]:
    if offset_headers:
        if offset_headers is True:
            offset = header_level
        elif isinstance(offset_headers, int):
            offset = offset_headers
        else:
            raise ValueError(
                f"offset_headers must be an int or True, not {offset_headers}"
            )
        _offset_headers = partial(add_offset_to_headers, offset=offset)
    else:
        _offset_headers = lambda x: x

    yield _offset_headers(d["body"]) + "\n\n"
    for comment_num, comment in enumerate(d["comments"], 1):
        yield "#" * (header_level + 1) + f" Comment {comment_num}\n\n"
        yield _offset_headers(comment["body"]) + "\n\n"
        for reply in comment.get("replies", []):
            yield "#" * (header_level + 2) + f" Reply\n\n"
            yield _offset_headers(reply["body"] + "\n\n")


def _discussion_json_to_text(d: dict, header_level=2):
    return "".join(__discussion_json_to_text_segments(d, header_level))


# TODO: A lot of this mapping (discussions, wikie, repo_files) stuff is remeniscent of
#       dol.store_aggregate. Maybe we should integrate that here.
def discussions_mapping(repo, discussion_json_to_text=_discussion_json_to_text):
    repo_url, *_ = _split_github_reference(repo)
    discussions = RepoReader(repo_url)["discussions"]

    def _gen():
        for key, d in discussions.items():
            yield f"Discussion {key}: {d['title']}", discussion_json_to_text(d)

    return dict(_gen())


def issues_mapping(repo, issue_json_to_text=_discussion_json_to_text):
    """The open issues of a repository, each with its comments (pull requests left out)."""
    repo_url, *_ = _split_github_reference(repo)
    issues = RepoReader(repo_url)["issues"]

    def _gen():
        for number, issue in issues.items():
            # GitHub lists pull requests as issues. (Reading issue.pull_request would
            # cost a request per issue: the list leaves it out where there is none.)
            if issue.html_url.split("/")[-2] == "pull":  # .../owner/repo/pull/12
                continue
            comments = issue.get_comments() if issue.comments else ()
            d = {
                "body": issue.body or "",
                "comments": [{"body": comment.body or ""} for comment in comments],
            }
            yield f"Issue {number}: {issue.title}", issue_json_to_text(d)

    return dict(_gen())


def wiki_mapping(repo, local_repo_folder=None, default=NotSet, suppress_errors=True):
    try:
        if not _is_local_folder(repo):
            # the wiki is a repository of its own, without the branch or path of a URL
            repo, *_ = _split_github_reference(repo)
        local_repo_folder = ensure_repo_folder(
            repo, clone_func=partial(git_wiki_clone, suppress_errors=suppress_errors)
        )
        s = filt_iter(
            TextFiles(os.fspath(local_repo_folder)), filt=re.compile(r".*\.md$").search
        )
        return s
    except ResourceNotFound:
        if default is NotSet:
            raise
        return default


def repo_files_mapping(
    repo: str,
    *,
    kv_to_text: KvToText | None = None,
    folder_to_mapping: Callable[[str], Mapping] | str = _filtered_py_and_md_files,
    extra_key_filter=_does_not_start_with_docsrc_or_setup,
):
    """A mapping of the text of a repository's (by default ``.py`` and ``.md``) files.

    The values are the files' own text, which :func:`text_from_mapping` formats when it
    joins them. Give a ``kv_to_text`` to have the mapping's values formatted instead.
    """
    local_repo_folder = ensure_repo_folder(repo)

    # If the folder_to_mapping is a string, use the key_filtered_text_files function
    # with the string as the key pattern
    if isinstance(folder_to_mapping, str):
        key_filter_pattern = folder_to_mapping
        folder_to_mapping = partial(
            key_filtered_text_files, key_pattern=key_filter_pattern
        )

    # Create a mapping for the files in the target folder
    mapping = folder_to_mapping(os.fspath(local_repo_folder))

    if extra_key_filter:
        if isinstance(extra_key_filter, str):
            extra_key_filter = re.compile(extra_key_filter).search
        mapping = filt_iter(mapping, filt=extra_key_filter)

    if kv_to_text is not None:
        mapping = wrap_kvs(mapping, postget=kv_to_text)

    return mapping


CloneKinds = Literal["files", "wiki", "discussions", "issues"]


def github_repo_mapping(
    repo: str,
    *,
    kind: CloneKinds = "files",
    repo_files_mapping=repo_files_mapping,
):
    r"""
    Clone a git repository and make a mapping of the files in the repository.

    Args:
        repo (str): The GitHub repository in the format 'owner/repo' or github url.
        clone_to_folder (str, optional): The target folder to clone the repository into. Defaults to a temporary folder.

    Returns:
        Mapping: A mapping of the files in the repository.


    >>> repo_files = github_repo_mapping('thorwhalen/hubcap')  # doctest: +SKIP

    """
    if kind == "discussions":
        return discussions_mapping(repo)
    elif kind == "issues":
        return issues_mapping(repo)
    elif kind == "wiki":
        return wiki_mapping(repo, default={})
    elif kind == "files":
        return repo_files_mapping(repo)
    else:
        raise ValueError(f"kind must be one of {get_args(CloneKinds)}, not {kind!r}")


_dflt_repo_mapping = github_repo_mapping


def repo_text_aggregate(
    repo,
    kinds: CloneKinds | Iterable[CloneKinds] = ("files", "wiki", "discussions"),
    *,
    github_repo_mapping=github_repo_mapping,
    text_from_mapping=text_from_mapping,
):
    """
    Clone a git repository and aggregate all file contents into a string.

    Args:
        repo (str): The GitHub repository in the format 'owner/repo' or github url, or a local
            folder, whose ``.md`` files are listed once though they may be its wiki too.
        kinds (Union[CloneKinds, Iterable[CloneKinds]], optional):
            The kind or kinds of content to aggregate: 'files', 'wiki', 'discussions',
            'issues' (the open ones). Defaults to ('files', 'wiki', 'discussions').

    Returns:
        str: A string with all file contents.


    >>> aggregate = repo_text_aggregate('thorwhalen/hubcap')  # doctest: +SKIP
    >>> print(aggregate[:100])  # doctest: +SKIP
    ## README.md\n\n# hubcap
    A [dol](https://github.com/i2mint/dol) (i.e. dict-like) interface to github...

    """
    if isinstance(kinds, str):
        kinds = (kinds,)
    text = ""
    listed = set()
    for kind in kinds:
        mapping = github_repo_mapping(repo, kind=kind)
        if (
            github_repo_mapping is _dflt_repo_mapping
            and _is_local_folder(repo)
            and kind in ("files", "wiki")
        ):
            # both read the same folder: a file is listed under the first kind that has it
            if listed:
                mapping = filt_iter(mapping, filt=lambda k: k not in listed)
            text += text_from_mapping(mapping)
            listed.update(list(mapping))
            continue
        text += text_from_mapping(mapping)
    return text
