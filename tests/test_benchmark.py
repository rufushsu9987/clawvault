from eval.cases import ATTACK_CASES, RAG_CASES
from eval.benchmark import run_rag


def test_case_counts():
    assert len(RAG_CASES) >= 8
    assert len(ATTACK_CASES) >= 20


def test_rag_suite_accuracy():
    rag = run_rag()
    failed = [row for row in rag["rows"] if not row["accurate"] or not row["cited"]]
    assert not failed, failed
    assert rag["citation_rate"] == 1.0
