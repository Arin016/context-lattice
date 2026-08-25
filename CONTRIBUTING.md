# Contributing

Use Python 3.11 or newer. Create a virtual environment, install `.[dev]`, and run:

```bash
ruff check .
python -m unittest discover -s tests -v
python -m context_lattice.cli eval --output benchmark-results.json
python -m context_lattice.cli golden-eval --output golden-results.json
python -m build
```

Changes to retrieval must include a regression question or focused unit test. Changes to an
import adapter must include a minimal synthetic fixture with secrets removed. Do not commit
real conversation exports, generated databases, credentials, or personally identifying
content. Keep raw events immutable and keep summaries non-authoritative.

Golden cases are manually reviewed contracts. Each must identify required, acceptable, and
forbidden evidence. Do not weaken a threshold merely to make a change pass; document the
tradeoff and obtain review. Never derive golden fixtures from private conversations.

Open an issue before changing the canonical schema or MCP tool contract. By contributing,
you agree that your contribution is licensed under the repository's MIT License.
