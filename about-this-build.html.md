# About this build

This documentation was built on **2026-12-23 01:50 UTC** from commit 80a1107 on branch master, for **hubcap 0.1.33** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.33) is behind the latest release on PyPI (0.1.34): `pip install hubcap` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 80a1107195baae7d3a846607930d04f85fc27519 |
| Branch              | master                                   |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/hubcap     |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/hubcap                                                             |
| Run          | 51221913832                                                                   |
| Ref          | refs/heads/master                                                             |
| Event commit | 80a1107195baae7d3a846607930d04f85fc27519 (in the history of the built commit) |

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

Latest release: 0.1.34, newer than the documented version (0.1.33).

## Reproduce

```bash
git clone https://github.com/thorwhalen/hubcap && cd hubcap
git checkout 80a1107195baae7d3a846607930d04f85fc27519
pip install "epythet==0.2.26"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
