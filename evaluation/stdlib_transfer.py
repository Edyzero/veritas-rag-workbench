"""Small out-of-domain check against the running interpreter's standard library docs."""

import gzip
import hashlib
import inspect
import json
import platform
import re
import shutil
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

# One question per document, plus negatives with no answer in this collection.
CASES = [
    (gzip.open, "What is the default compresslevel for opening a gzip-compressed file?", "9"),
    (
        textwrap.wrap,
        "What does wrapping a single paragraph of text return?",
        "list of wrapped lines",
    ),
    (
        textwrap.shorten,
        "What happens to whitespace before truncating text to a width?",
        "collapsed",
    ),
    (
        shutil.copyfile,
        "If follow_symlinks is unset and src is a symbolic link, what is created?",
        "symlink",
    ),
    (
        shutil.copytree,
        "Which flag can silence errors for dangling symlinks in a copied directory tree?",
        "ignore_dangling_symlinks",
    ),
    (
        shutil.move,
        "How is a move performed when the destination is on our current filesystem?",
        "rename",
    ),
    (
        shutil.make_archive,
        "What do root_dir and base_dir default to when creating an archive?",
        "current directory",
    ),
    (shutil.which, "Which result indicates a command was not found on PATH?", "None"),
    (tempfile.mkdtemp, "Who is responsible for deleting the temporary directory?", "caller"),
    (tempfile.mkstemp, "Which pair is returned when creating a unique temporary file?", "fd, name"),
    (json.loads, "Which JSON hook receives an ordered list of pairs?", "object_pairs_hook"),
    (
        json.dumps,
        "What exception can serialization raise for a circular reference when check_circular is false?",
        "RecursionError",
    ),
    (None, "What is the maximum supported gzip archive size in gigabytes?", None),
    (None, "Which Python release introduced the JSON decoder?", None),
    (None, "What is the hourly storage cost for temporary directories?", None),
    (None, "Which encryption algorithm secures archived files by default?", None),
]


def evaluate() -> dict:
    sources = {}
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        docs = root / "docs"
        docs.mkdir()
        for func, _, _ in CASES:
            if func is None:
                continue
            name = f"{func.__module__}.{func.__name__}"
            content = f"# {name}\n\n{inspect.getdoc(func)}\n".encode()
            (docs / f"{name}.md").write_bytes(content)
            sources[name] = hashlib.sha256(content).hexdigest()
        settings = Settings(
            database_url=f"sqlite:///{root.as_posix()}/transfer.db",
            corpus_auto_seed_dir=str(docs),
            upload_dir=str(root / "uploads"),
            embedder_backend="hash",
            reranker_backend="lexical",
            verifier_nli_enabled=False,
            enable_cloud_providers=False,
            min_lexical_rerank_threshold=0.22,
        )
        with TestClient(create_app(settings)) as client:
            if client.get("/api/health").json()["document_count"] != len(sources):
                raise RuntimeError("Incomplete transfer corpus")
            for func, question, anchor in CASES:
                result = (
                    client.post(
                        "/api/query",
                        json={
                            "question": question,
                            "provider": "extractive",
                            "retrieval_mode": "hybrid_rerank",
                            "chunking_strategy": "structural",
                        },
                    )
                    .raise_for_status()
                    .json()
                )
                expected = (
                    f"{func.__module__}-{func.__name__}".upper().replace("_", "-") if func else None
                )
                selected = [s["doc_code"] for s in result["citation_sources"]]
                cited = {cid for c in result["claims"] for cid in c["valid_cited_chunk_ids"]}
                evidence = [s for s in result["citation_sources"] if s["chunk_id"] in cited]
                hit = None
                if anchor:
                    pattern = r"(?<!\w)" + re.escape(anchor) + r"(?!\w)"

                    def contains(text: str, regex: str = pattern) -> bool:
                        return bool(re.search(regex, " ".join(text.split()), re.IGNORECASE))

                    hit = (
                        not result["abstained"]
                        and contains(result["answer"])
                        and any(
                            s["doc_code"] == expected
                            and contains(s["text"])
                            and any(
                                s["chunk_id"] in claim["valid_cited_chunk_ids"]
                                and contains(claim["claim_text"])
                                for claim in result["claims"]
                            )
                            for s in evidence
                        )
                    )
                rows.append(
                    {
                        "question": question,
                        "expected": expected,
                        "anchor": anchor,
                        "selected": selected,
                        "cited": [s["doc_code"] for s in evidence],
                        "abstained": result["abstained"],
                        "answer": result["answer"],
                        "cited_anchor_hit": hit,
                    }
                )
    positives = [r for r in rows if r["expected"]]
    negatives = [r for r in rows if not r["expected"]]
    return {
        "python": platform.python_version(),
        "provider": result["model_name"],
        "source_sha256": sources,
        "summary": {
            "answerable": len(positives),
            "expected_source_selected": sum(r["expected"] in r["selected"] for r in positives),
            "cited_anchor_hits": sum(r["cited_anchor_hit"] for r in positives),
            "unanswerable": len(negatives),
            "correct_abstentions": sum(r["abstained"] for r in negatives),
        },
        "cases": rows,
    }


if __name__ == "__main__":
    report = evaluate()
    (ROOT / "reports" / "stdlib-transfer.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(report["summary"])
