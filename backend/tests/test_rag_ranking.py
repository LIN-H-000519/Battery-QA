import numpy as np

from app.services.rag_service import _expanded_query_terms, _rank_documents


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
