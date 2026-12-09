from eval.schema import CitationSpec, EvalCase
from eval.scoring import (
    answer_facts_ok,
    citation_acceptable_for_response,
    hit_at_k,
    reciprocal_rank,
    refusal_ok,
)


class _Hit:
    def __init__(
        self,
        doc_id: str,
        title: str,
        section_title: str,
        section_number: str | None = None,
        text: str = "",
    ) -> None:
        self.doc_id = doc_id
        self.title = title
        self.section_title = section_title
        self.section_number = section_number
        self.text = text


class _Cite:
    def __init__(self, doc_id: str, title: str, section: str) -> None:
        self.doc_id = doc_id
        self.title = title
        self.section = section


def test_hit_at_1_and_mrr():
    acceptable = ((CitationSpec(doc_id="hr-leave-policy", section="Annual Leave"),),)
    ranked = [
        _Hit("finance-expense-policy", "Expenses", "Meals"),
        _Hit("hr-leave-policy", "Leave Policy", "Annual Leave"),
    ]
    assert hit_at_k(ranked, acceptable, 1) is False
    assert hit_at_k(ranked, acceptable, 2) is True
    assert reciprocal_rank(ranked, acceptable) == 0.5


def test_answer_facts_and_citation():
    case = EvalCase(
        id="Q1",
        type="answer",
        key="hr",
        required_facts=("24",),
        forbidden_facts=("20",),
        acceptable_citations=((CitationSpec(doc_id="hr-leave-policy", section="Annual Leave"),),),
    )
    assert answer_facts_ok(case, "Employees receive 24 days of leave.")
    assert not answer_facts_ok(case, "Employees receive 20 days of leave.")
    cites = [_Cite("hr-leave-policy", "Leave Policy", "Annual Leave")]
    assert citation_acceptable_for_response(case.acceptable_citations, cites)


def test_citation_group_covers_multiple_sections():
    acceptable = (
        (
            CitationSpec(doc_id="all-employee-handbook", section_number="11.3"),
            CitationSpec(doc_id="all-employee-handbook", section_number="10.6"),
        ),
    )
    cites = [
        _Cite("all-employee-handbook", "Handbook", "11.3 Devices"),
        _Cite("all-employee-handbook", "Handbook", "10.6 Accidents"),
    ]
    assert citation_acceptable_for_response(acceptable, cites)


def test_refusal_idk():
    case = EvalCase(
        id="Q36",
        type="refusal",
        key="any",
        question="pets?",
    )
    assert refusal_ok(
        case,
        answer="I don't know",
        status="not_found",
        citations=[],
        idk_message="I don't know",
    )