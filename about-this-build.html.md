# About this build

This documentation was built on **2026-12-23 11:14 UTC** from commit 4eef365 on branch master, for **hubcap 0.1.37** (from pyproject.toml).

#### NOTE
Nothing suggests a mismatch: the tree was clean at the commit above, and the documented version is the one on PyPI.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 4eef365818f43d5c063e3716626109550039e1ef |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/hubcap     |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/hubcap                                                             |
| Run          | 51317923761                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 4eef365818f43d5c063e3716626109550039e1ef (in the history of the built commit) |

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

Latest release: 0.1.37, the same as the documented version.

## Reproduce

```bash
git clone https://github.com/thorwhalen/hubcap && cd hubcap
git checkout 4eef365818f43d5c063e3716626109550039e1ef
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
