# About this build

This documentation was built on **2026-12-23 10:10 UTC** from commit a606404 on branch master, for **hubcap 0.1.35** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.35) is behind the latest release on PyPI (0.1.36): `pip install hubcap` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | a606404c1be7df3fa95aeb9cc73b3186f621bf9f |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/hubcap     |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/hubcap                                                             |
| Run          | 51305578462                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | a606404c1be7df3fa95aeb9cc73b3186f621bf9f (in the history of the built commit) |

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

Latest release: 0.1.36, newer than the documented version (0.1.35).

## Reproduce

```bash
git clone https://github.com/thorwhalen/hubcap && cd hubcap
git checkout a606404c1be7df3fa95aeb9cc73b3186f621bf9f
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
