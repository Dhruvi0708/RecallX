from recallx_api.knowledge_graph import build_knowledge_graph, extract_entities


def _file(file_id: int, name: str, text: str, folder: str = "research") -> dict:
    return {
        "file_id": file_id,
        "folder_id": folder,
        "folder_name": folder.title(),
        "name": name,
        "relative_path": name,
        "category": "Document",
        "modified_at": "2026-12-01T12:00:00+00:00",
        "text": text,
    }


def test_entity_extraction_finds_names_acronyms_and_links():
    entities = extract_entities("RecallX uses PostgreSQL and OpenAI. Contact team@example.com at https://example.com/docs")
    normalized = {entity.casefold() for entity in entities}
    assert {"recallx", "postgresql", "openai", "team@example.com", "https://example.com/docs"} <= normalized


def test_graph_edges_explain_shared_entities_and_topics():
    files = [
        _file(1, "OpenAI research.md", "OpenAI develops retrieval systems for semantic search."),
        _file(2, "Search notes.md", "OpenAI retrieval systems improve semantic search."),
        _file(3, "Garden list.md", "Tomatoes need sun and water.", folder="personal"),
    ]

    graph = build_knowledge_graph(files)
    edge = next(edge for edge in graph["edges"] if {edge["source"], edge["target"]} == {1, 2})
    assert edge["relationship_type"] == "shared_entity"
    assert any("OpenAI" in reason for reason in edge["reasons"])
    assert edge["confidence"] == edge["strength"]
    assert all({"source", "target", "reasons", "confidence"} <= edge.keys() for edge in graph["edges"])
    assert not any({edge["source"], edge["target"]} == {1, 3} for edge in graph["edges"])


def test_graph_is_bounded_and_excludes_empty_and_unindexed_content():
    files = [_file(index, f"Shared notes {index}.md", "RecallX graph search retrieval.") for index in range(1, 20)]
    files.extend([_file(100, "empty.md", ""), {"file_id": 101, "name": "no text"}])

    graph = build_knowledge_graph(files, max_nodes=7, max_edges=5)
    assert len(graph["nodes"]) == 7
    assert len(graph["edges"]) <= 5
    assert all(node["file_id"] not in {100, 101} for node in graph["nodes"])
    assert all(edge["source"] != edge["target"] for edge in graph["edges"])


def test_topic_only_edges_require_minimum_overlap_and_are_reproducible():
    files = [
        _file(1, "Quarterly planning.md", "quarterly planning roadmap budget"),
        _file(2, "Quarterly roadmap.md", "quarterly planning roadmap budget"),
    ]
    assert build_knowledge_graph(files) == build_knowledge_graph(files)
    edge = build_knowledge_graph(files)["edges"][0]
    assert edge["relationship_type"] == "shared_topic"
    assert edge["shared_topics"]
    assert edge["confidence"] >= 0.12


def test_discover_graph_route_returns_evidence_policy_and_valid_nodes(monkeypatch):
    from recallx_api import main

    monkeypatch.setattr(main, "explore_files", lambda _limit: [_file(7, "OpenAI notes.md", "OpenAI retrieval notes.")])
    response = main.discover_graph()
    assert response["nodes"][0]["file_id"] == 7
    assert response["generated_at"]
    assert "shared named entities" in response["evidence_policy"]


def test_discover_graph_reuses_cached_relationships_until_file_content_changes(monkeypatch):
    from recallx_api import main

    fixtures = [_file(7, "OpenAI notes.md", "OpenAI retrieval notes.")]
    calls = []
    original_builder = main.build_knowledge_graph

    def count_build(files, **kwargs):
        calls.append(1)
        return original_builder(files, **kwargs)

    monkeypatch.setattr(main, "explore_files", lambda _limit: list(fixtures))
    monkeypatch.setattr(main, "build_knowledge_graph", count_build)
    main._graph_cache_signature = None
    main._graph_cache_payload = None
    main.discover_graph()
    main.discover_graph()
    fixtures[0] = _file(7, "OpenAI notes.md", "OpenAI retrieval documents updated.")
    main.discover_graph()

    assert len(calls) == 2
