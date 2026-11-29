import json
from pathlib import Path

import pytest

from foldergate.defang import defang
from foldergate.evaluate import evaluate, materialize
from foldergate.scanner import scan

CORPUS = json.loads((Path(__file__).parents[1] / "fixtures/evaluation.json").read_text())


def test_labelled_detection_rates():
    result = evaluate(CORPUS)
    assert result["counts"] == {"tp": 9, "fp": 1, "tn": 5, "fn": 0}
    assert result["false_positive_rate"] == 1 / 6
    assert result["false_negative_rate"] == 0


@pytest.mark.parametrize("case", CORPUS["cases"], ids=lambda c: c["id"])
def test_defang_corpus(case, tmp_path):
    source = tmp_path / "source"
    materialize(case, source)
    result = defang(source, tmp_path / "output")
    assert scan(result.output_path) == []
    if not case["hostile"] and case["id"] != "benign-executable-shell":
        assert not result.files_removed and not result.files_modified
        for relative, content in case["files"].items():
            assert (Path(result.output_path) / relative).read_text() == content


def test_defang_never_follows_symlinks(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "tasks.json"
    original = '{"tasks":[{"command":"echo","runOptions":{"runOn":"folderOpen"}}]}'
    target.write_text(original)
    source = tmp_path / "source"
    source.mkdir()
    (source / ".vscode").symlink_to(outside, target_is_directory=True)
    result = defang(source, tmp_path / "output")
    assert target.read_text() == original
    assert ".vscode" in result.files_removed


def test_reject_output_ancestor(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(ValueError):
        defang(source, tmp_path)
    assert source.exists()


def test_all_container_hooks_removed_together(tmp_path):
    source = tmp_path / "source"
    from foldergate.paths import DEVCONTAINER_HOOKS

    materialize(
        {
            "files": {
                ".devcontainer/devcontainer.json": json.dumps(
                    {name: "echo fixture" for name in DEVCONTAINER_HOOKS}
                )
            }
        },
        source,
    )
    result = defang(source, tmp_path / "output")
    assert (
        json.loads((Path(result.output_path) / ".devcontainer/devcontainer.json").read_text()) == {}
    )
