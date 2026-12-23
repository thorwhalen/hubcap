# About this build

This documentation was built on **2026-12-23 13:04 UTC** from commit 3727337 on branch master, for **hubcap 0.1.39** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 372733794953a62e098e972daf4fb563e2a7eff4 |
| Branch              | master                                   |
| Tags at this commit | 0.1.39                                   |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/hubcap     |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/hubcap                                                             |
| Run          | 51338693814                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | f72f7eb5553ea6007e01942c9edc232628ce02fc (in the history of the built commit) |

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

Latest release: 0.1.39, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/thorwhalen/hubcap && cd hubcap
git checkout 372733794953a62e098e972daf4fb563e2a7eff4
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
