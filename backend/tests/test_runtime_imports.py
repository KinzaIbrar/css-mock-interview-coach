"""Guards backend.md §5: the running app must never import FAISS, sentence-transformers or torch,
even though they happen to be installed in this dev venv (faiss-cpu is a test-only dependency per
requirements-dev.txt; sentence-transformers/torch are research-only per research/requirements.txt and
are not installed here at all in CI's backend-tests job).

Poisoning sys.modules (setting an entry to None) makes Python's import machinery raise ImportError on
any subsequent `import <name>`, regardless of whether the real package is actually installed -- so this
test catches a regression (e.g. someone moving a lazy import to module scope) even on a machine where
all three packages happen to be present.
"""

import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

_POISON_AND_IMPORT = """
import sys
for name in ("faiss", "sentence_transformers", "torch"):
    sys.modules[name] = None
import app.main  # noqa: F401
import app.rag.vector.loader  # noqa: F401
import app.rag.vector.embedder  # noqa: F401
import app.rag.vector.vector_retriever  # noqa: F401
import app.rag.vector.evidence  # noqa: F401
print("OK")
"""


def test_app_imports_without_faiss_sentence_transformers_or_torch():
    # Not -I (isolated mode): on Python >= 3.11 that also drops the current directory from sys.path,
    # which would stop `app` itself from being importable. This is our own trusted test code, run from
    # the backend directory exactly as uvicorn is (see CLAUDE.md's run command) -- isolation from a
    # downloaded/untrusted script is not the concern here.
    result = subprocess.run(
        [sys.executable, "-c", _POISON_AND_IMPORT],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert "OK" in result.stdout
