"""Shared pytest configuration.

The tests run fully offline and deterministically:

* ``EMBEDDING_PROVIDER=local`` uses Chroma's cached ONNX MiniLM model.
* ``OPENAI_API_KEY`` is blanked so no test can accidentally call a paid API.
  Tests that need a model inject a fake one explicitly.
"""

from __future__ import annotations

import os

os.environ["EMBEDDING_PROVIDER"] = "local"
os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENROUTER_API_KEY"] = ""
os.environ["OPENROUTER_MODEL"] = ""
os.environ["OPENROUTER_BASE_URL"] = ""
os.environ["PYTHONIOENCODING"] = "utf-8"
