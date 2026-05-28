import json
from pathlib import Path

import numpy as np

from app.services.rag_service import _bm25_scores, _expanded_query_terms, _rank_documents


def test_hybrid_ranking_boosts_domain_keyword_matches():
    documents = [
        {
            "id": "general",
            "page_content": "An electrochemical cell consists of two electrodes and an electrolyte.",
            "metadata": {"file_name": "general.pdf", "page": 1},
        },
        {
            "id": "dendrite",
            "page_content": (
                "Dendrite elimination can be achieved by incorporating lithium reactive "
                "materials into separator layers to suppress lithium dendrites."
            ),
            "metadata": {"file_name": "safe-lithium-metal.pdf", "page": 42},
        },
    ]
    vector_scores = np.array([0.61, 0.53], dtype=np.float32)

    ranked = _rank_documents(
        documents,
        vector_scores,
        "What strategies are mentioned for lithium dendrite inhibition or elimination?",
        k=2,
    )

    assert ranked[0].metadata["file_name"] == "safe-lithium-metal.pdf"
    assert ranked[0].score > ranked[1].score
    assert "BM25" in ranked[0].routes
    assert "Domain" in ranked[0].routes
    assert ranked[0].sparse_score > 0
    assert ranked[0].domain_score > 0


def test_chinese_query_expands_to_english_battery_terms():
    terms = _expanded_query_terms("锂枝晶如何抑制？电解液溶剂化结构有什么作用？")

    assert "dendrite" in terms
    assert "suppress" in terms
    assert "electrolyte" in terms
    assert "solvation" in terms


def test_hybrid_ranking_boosts_chinese_lithium_plating_query():
    documents = [
        {
            "id": "general",
            "page_content": "Battery cells contain cathodes, anodes, separators, and current collectors.",
            "metadata": {"file_name": "general.pdf", "page": 1},
        },
        {
            "id": "plating",
            "page_content": (
                "Lithium plating and uneven lithium deposition on lithium metal anodes "
                "can reduce Coulombic efficiency and cycling stability."
            ),
            "metadata": {"file_name": "plating.pdf", "page": 8},
        },
    ]
    vector_scores = np.array([0.62, 0.50], dtype=np.float32)

    ranked = _rank_documents(documents, vector_scores, "析锂如何影响库伦效率和循环寿命？", k=2)

    assert ranked[0].metadata["file_name"] == "plating.pdf"


def test_bm25_scores_sparse_keyword_route_without_embeddings():
    documents = [
        {
            "id": "general",
            "page_content": "Battery cells contain electrodes and separators.",
            "metadata": {"file_name": "general.pdf", "page": 1},
        },
        {
            "id": "sei",
            "page_content": "Electrolyte solvation structure changes SEI formation on lithium metal anodes.",
            "metadata": {"file_name": "sei.pdf", "page": 5},
        },
    ]

    scores = _bm25_scores(documents, "电解液溶剂化结构如何影响 SEI？")

    assert scores[1] > scores[0]


def test_retrieval_eval_set_covers_chinese_and_english_questions():
    eval_path = Path(__file__).resolve().parents[2] / "data" / "examples" / "retrieval_eval_questions.json"
    cases = json.loads(eval_path.read_text(encoding="utf-8"))

    assert len(cases) == 30
    assert len({case["document_file"] for case in cases}) == 10
    assert all(sum(case["document_file"] == document for case in cases) == 3 for document in {case["document_file"] for case in cases})
    assert all(case["expected_terms"] for case in cases)
    assert all(case["document_file"].endswith(".pdf") for case in cases)
