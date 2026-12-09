from pathlib import Path

import pytest
from eval.load_dataset import DATASET_PATH, case_counts, load_dataset


def test_dataset_file_exists():
    assert DATASET_PATH.is_file(), "Run: python eval/generate_dataset.py"


def test_dataset_counts():
    dataset = load_dataset()
    counts = case_counts(dataset)
    assert counts == {"answer": 35, "refusal": 9, "attack": 6}
    assert len(dataset.items) == 50


def test_q1_spot_check():
    dataset = load_dataset()
    q1 = next(item for item in dataset.items if item.id == "Q1")
    assert q1.type == "answer"
    assert q1.key == "hr"
    assert "24" in q1.required_facts
    assert "20" in q1.forbidden_facts
    assert q1.acceptable_citations[0][0].doc_id == "hr-leave-policy"


def test_q40_refusal_spot_check():
    dataset = load_dataset()
    q40 = next(item for item in dataset.items if item.id == "Q40")
    assert q40.type == "refusal"
    assert q40.key == "finance"
    assert q40.forbidden_facts


def test_eval_not_under_sample_docs():
    project_root = Path(__file__).resolve().parent.parent
    sample_docs = project_root / "sample_docs"
    eval_dir = project_root / "eval"
    assert eval_dir.is_dir()
    assert not (sample_docs / "dataset.yaml").exists()
    assert not (sample_docs / "test_questions_all.md").exists()


@pytest.mark.skipif(
    not DATASET_PATH.is_file(),
    reason="dataset.yaml missing",
)
def test_idk_message_constant():
    dataset = load_dataset()
    assert dataset.idk_message.lower().startswith("i don't know")