"""RAG-specific Prometheus signals must be bounded and reflect real work.

These tests deliberately check telemetry wiring in the document-answer path,
not just that metric objects can be imported.
"""

import uuid

import pytest
from prometheus_client import REGISTRY


def _value(name, **labels):
    value = REGISTRY.get_sample_value(name, labels)
    return 0.0 if value is None else value


def test_rag_retrieval_records_result_latency_and_context_chunk_count():
    from modules import prometheus_metrics as pm

    before_hits = _value("llama_agent_rag_retrievals_total", result="hit")
    before_errors = _value("llama_agent_rag_retrievals_total", result="error")
    before_time = _value("llama_agent_rag_retrieval_seconds_count")
    before_chunks = _value("llama_agent_rag_retrieved_chunks_count")
    before_chunk_sum = _value("llama_agent_rag_retrieved_chunks_sum")

    pm.record_rag_retrieval("hit", 0.125, 3)
    pm.record_rag_retrieval("unbounded-user-input", 0.0, 0)

    assert _value("llama_agent_rag_retrievals_total", result="hit") == before_hits + 1
    assert _value("llama_agent_rag_retrievals_total", result="error") == before_errors + 1
    assert _value("llama_agent_rag_retrieval_seconds_count") == before_time + 2
    assert _value("llama_agent_rag_retrieved_chunks_count") == before_chunks + 2
    assert _value("llama_agent_rag_retrieved_chunks_sum") == before_chunk_sum + 3


def test_rag_citation_and_cache_labels_are_bounded():
    from modules.prometheus_metrics import (
        record_rag_answer_cache_access,
        record_rag_citation_check,
    )

    before_valid = _value("llama_agent_rag_citation_checks_total", result="valid")
    before_invalid = _value("llama_agent_rag_citation_checks_total", result="invalid")
    before_rag = _value(
        "llama_agent_rag_answer_cache_accesses_total",
        cache="rag", outcome="hit",
    )
    before_memory = _value(
        "llama_agent_rag_answer_cache_accesses_total",
        cache="memory", outcome="miss",
    )
    before_other_miss = _value(
        "llama_agent_rag_answer_cache_accesses_total",
        cache="other", outcome="miss",
    )

    record_rag_citation_check("valid")
    record_rag_citation_check("made-up-result")
    record_rag_answer_cache_access("rag", "hit")
    record_rag_answer_cache_access("memory", "miss")
    record_rag_answer_cache_access("untrusted-cache-name", "miss")

    assert _value("llama_agent_rag_citation_checks_total", result="valid") == before_valid + 1
    assert _value("llama_agent_rag_citation_checks_total", result="invalid") == before_invalid + 1
    assert _value(
        "llama_agent_rag_answer_cache_accesses_total",
        cache="rag", outcome="hit",
    ) == before_rag + 1
    assert _value(
        "llama_agent_rag_answer_cache_accesses_total",
        cache="memory", outcome="miss",
    ) == before_memory + 1
    assert REGISTRY.get_sample_value(
        "llama_agent_rag_answer_cache_accesses_total",
        {"cache": "untrusted-cache-name", "outcome": "miss"},
    ) is None
    assert _value(
        "llama_agent_rag_answer_cache_accesses_total",
        cache="other", outcome="miss",
    ) == before_other_miss + 1


def test_runtime_profile_uses_only_fixed_labels():
    from modules.prometheus_metrics import set_rag_runtime_info

    set_rag_runtime_info(
        mode="optimized",
        vector_store="shared_chroma",
        reranker="onnx",
        crag="on",
        hybrid="on",
        semantic_cache="on",
        contextual="off",
        decompose="off",
    )
    labels = {
        "mode": "optimized",
        "vector_store": "shared_chroma",
        "reranker": "onnx",
        "crag": "on",
        "hybrid": "on",
        "semantic_cache": "on",
        "contextual": "off",
        "decompose": "off",
    }
    assert REGISTRY.get_sample_value("llama_agent_rag_runtime_info", labels) == 1

    set_rag_runtime_info(
        mode="user-id-or-url",
        vector_store="https://private-host",
        reranker="arbitrary-model-path",
        crag="secret",
        hybrid="on",
        semantic_cache="on",
        contextual="off",
        decompose="off",
    )
    safe_labels = {
        "mode": "unknown",
        "vector_store": "unknown",
        "reranker": "unknown",
        "crag": "unknown",
        "hybrid": "on",
        "semantic_cache": "on",
        "contextual": "off",
        "decompose": "off",
    }
    assert REGISTRY.get_sample_value("llama_agent_rag_runtime_info", safe_labels) == 1


def test_document_retrieval_path_records_hits_empty_and_failures(monkeypatch):
    from modules import doc_answers
    import modules.prometheus_metrics as pm

    seen = []
    monkeypatch.setattr(
        pm, "record_rag_retrieval",
        lambda result, seconds, chunks: seen.append((result, seconds, chunks)),
    )

    class HitRag:
        def retrieve(self, query, history="", top_k=1):
            return [{"file": "guide.txt", "chunk_index": 2, "content": "A fact", "similarity": 0.9}]

    class EmptyRag:
        def retrieve(self, query, history="", top_k=1):
            return []

        def get_context(self, query, top_k=1):
            return "No relevant documents found for this query."

    class BrokenRag(EmptyRag):
        def get_context(self, query, top_k=1):
            raise RuntimeError("storage unavailable")

    hit_context = doc_answers._retrieve_context(HitRag(), "fact")
    empty_context = doc_answers._retrieve_context(EmptyRag(), "missing")
    error_context = doc_answers._retrieve_context(BrokenRag(), "missing")

    assert "guide.txt" in hit_context
    assert empty_context == "No relevant documents found for this query."
    assert error_context == ""
    assert [event[0] for event in seen] == ["hit", "empty", "error"]
    assert seen[0][2] == 1
    assert seen[1][2] == 0 and seen[2][2] == 0
    assert all(event[1] >= 0 for event in seen)


def test_rag_layer_answer_cache_hit_is_counted(monkeypatch):
    from modules import doc_answers
    import modules.prometheus_metrics as pm

    answer = "A cached answer from the RAG layer, long enough to be usable."
    query = "unique RAG cache query " + uuid.uuid4().hex
    seen = []
    monkeypatch.setattr(
        pm, "record_rag_answer_cache_access",
        lambda cache, outcome: seen.append((cache, outcome)),
    )

    class CachedRag:
        def get_cached_answer(self, q):
            assert q == query
            return answer

    assert doc_answers.answer_from_documents(query, CachedRag()) == answer
    assert seen == [("memory", "miss"), ("rag", "hit")]


def test_per_document_comparison_retrieval_records_context_and_errors(monkeypatch):
    from modules import doc_answers
    import modules.prometheus_metrics as pm

    seen = []
    monkeypatch.setattr(
        pm, "record_rag_retrieval",
        lambda result, seconds, chunks: seen.append((result, seconds, chunks)),
    )

    class ComparisonRag:
        def get_context_for_document(self, query, filename, top_k=4):
            return f"--- Source: {filename} (chunk 0) ---\nA comparison fact."

    class BrokenComparisonRag:
        def get_context_for_document(self, query, filename, top_k=4):
            raise RuntimeError("storage unavailable")

    context = doc_answers._retrieve_document_context(
        ComparisonRag(), "pricing", "report.pdf"
    )
    assert "report.pdf" in context
    assert seen[0][0] == "hit" and seen[0][2] == 1

    with pytest.raises(RuntimeError, match="storage unavailable"):
        doc_answers._retrieve_document_context(
            BrokenComparisonRag(), "pricing", "report.pdf"
        )
    assert seen[1][0] == "error" and seen[1][2] == 0


def test_document_answer_cache_hit_is_counted(monkeypatch):
    from modules import doc_answers
    import modules.prometheus_metrics as pm

    answer = "A cached answer that is long enough to be considered usable."
    seen = []
    monkeypatch.setattr(doc_answers._doc_answer_cache, "get", lambda key: answer)
    monkeypatch.setattr(
        pm, "record_rag_answer_cache_access",
        lambda cache, outcome: seen.append((cache, outcome)),
    )

    assert doc_answers.answer_from_documents("a fresh question", object()) == answer
    assert seen == [("memory", "hit")]


def test_document_citation_wiring_records_valid_and_invalid_results():
    from modules.doc_answers import _check_doc_citations
    before_valid = _value("llama_agent_rag_citation_checks_total", result="valid")
    before_invalid = _value("llama_agent_rag_citation_checks_total", result="invalid")
    context = "--- Source: report.pdf (chunk 0) ---\nRevenue grew 20%."

    assert _check_doc_citations("Revenue grew 20% (report.pdf, chunk 0).", context) == (
        "Revenue grew 20% (report.pdf, chunk 0)."
    )
    _check_doc_citations("Revenue grew 20% (invented.pdf, chunk 9).", context)

    assert _value("llama_agent_rag_citation_checks_total", result="valid") == before_valid + 1
    assert _value("llama_agent_rag_citation_checks_total", result="invalid") == before_invalid + 1
