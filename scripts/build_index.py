"""Build the Chroma index from the three supplied PDFs.

Usage:
    python scripts/build_index.py
    python scripts/build_index.py --offline
    python scripts/build_index.py --force --offline

``--offline`` forces the local ONNX MiniLM embedding, which needs no API key.
The script never modifies the PDFs; it only replaces the generated ``data/chroma``
directory and ``data/index_manifest.json``.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild even when the index manifest is still valid.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Force the local embedding and never call OpenAI.",
    )
    args = parser.parse_args()

    if args.offline:
        os.environ["EMBEDDING_PROVIDER"] = "local"

    # Imported after the environment is set, so settings and embeddings agree.
    from src.config import CHROMA_DIR, MANIFEST_PATH
    from src.embeddings import embedding_status
    from src.ingest import build_vector_store, index_status

    try:
        store = build_vector_store(force=args.force)
        status = index_status()
        count = store._collection.count()  # read-only inspection
    except Exception as exc:
        print(f"ERROR: could not build the index: {exc}", file=sys.stderr)
        return 1

    print("Chroma index ready")
    print(f"  directory          : {CHROMA_DIR}")
    print(f"  manifest           : {MANIFEST_PATH}")
    print(f"  documents          : {len(status.get('documents', []))}")
    print(f"  pages              : {status.get('page_count')}")
    print(f"  chunks in manifest : {status.get('chunk_count')}")
    print(f"  vectors in Chroma  : {count}")
    print(f"  embedding          : {embedding_status()['signature']}")
    print(f"  embedding provider : {embedding_status()['provider']}")
    print(f"  stale              : {status.get('stale')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
