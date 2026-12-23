# About this build

This documentation was built on **2026-12-23 10:29 UTC** from commit 6ed7ebb on branch master, for **hubcap 0.1.36** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.36) is behind the latest release on PyPI (0.1.37): `pip install hubcap` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 6ed7ebb54eeaf841b635d7348ac246a73771730c |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/hubcap     |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/hubcap                                                             |
| Run          | 51309229908                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 6ed7ebb54eeaf841b635d7348ac246a73771730c (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.26  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme pydata_sphinx_theme) |
| accent        | #006e52                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.37, newer than the documented version (0.1.36).

## Reproduce

```bash
git clone https://github.com/thorwhalen/hubcap && cd hubcap
git checkout 6ed7ebb54eeaf841b635d7348ac246a73771730c
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
