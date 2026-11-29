"""Evaluate static detection on a labelled synthetic corpus; never execute files."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from foldergate.scanner import scan


def materialize(case: dict, root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for relative, content in case["files"].items():
        path = root / relative
        if Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ValueError("corpus paths must stay inside a case")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    for relative in case.get("executable", []):
        if relative not in case["files"]:
            raise ValueError("executable path must belong to the case")
        (root / relative).chmod(0o755)


def evaluate(corpus: dict) -> dict:
    if corpus.get("schema_version") != 1:
        raise ValueError("unsupported corpus version")
    rows = []
    counts = dict(tp=0, fp=0, tn=0, fn=0)
    with TemporaryDirectory(prefix="foldergate-eval-") as directory:
        for index, case in enumerate(corpus["cases"]):
            root = Path(directory) / str(index)
            materialize(case, root)
            findings = scan(root)
            detected = bool(findings)
            category = (
                ("tp" if detected else "fn") if case["hostile"] else ("fp" if detected else "tn")
            )
            counts[category] += 1
            rows.append(
                {
                    "id": case["id"],
                    "hostile": case["hostile"],
                    "detected": detected,
                    "category": category,
                    "vectors": sorted({f.vector for f in findings}),
                }
            )
    negatives, positives = counts["fp"] + counts["tn"], counts["tp"] + counts["fn"]
    return {
        "schema_version": 1,
        "counts": counts,
        "false_positive_rate": counts["fp"] / negatives if negatives else None,
        "false_negative_rate": counts["fn"] / positives if positives else None,
        "cases": rows,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.corpus.read_text())), indent=2))
