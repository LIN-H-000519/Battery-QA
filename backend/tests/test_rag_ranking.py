import numpy as np

from app.services.rag_service import _rank_documents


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
