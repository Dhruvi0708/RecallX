"""Bounded, evidence-backed entity and topic links for the local knowledge graph."""

from __future__ import annotations

from collections import Counter, defaultdict
import math
import re
from typing import Any
from urllib.parse import urlsplit


_ENTITY_PATTERNS = (
    re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE),
    re.compile(r"\b[A-Z]{2,}(?:[-_][A-Z0-9]+)*\b"),
    re.compile(r"\b[A-Z][a-z]+[A-Z][A-Za-z0-9]*\b"),
    re.compile(r"\b[A-Z][a-z][\w'-]*(?:\s+(?:[A-Z][a-z][\w'-]*|of|and|the)){1,3}\b"),
)
_ENTITY_STOP = {"The New", "The Old", "The File", "The Document", "This Week", "Project Status", "Release Notes", "User Guide"}


def _entity_key(label: str) -> str:
    value = label.strip().rstrip("/")
    if "@" in value and not value.lower().startswith(("http://", "https://")):
        return "email:" + value.casefold()
    if value.casefold().startswith(("http://", "https://", "www.")):
        parsed = urlsplit(value if "://" in value else "//" + value)
        host = (parsed.hostname or "").casefold().removeprefix("www.")
        path = parsed.path.rstrip("/")
        return f"url:{host}{path.casefold()}"
    return "name:" + re.sub(r"\s+", " ", value).casefold()


def extract_entities(value: str, limit: int = 24) -> list[str]:
    """Extract conservative proper-name, acronym, URL and email entities without a model."""
    matches: dict[str, str] = {}
    for pattern in _ENTITY_PATTERNS:
        for raw in pattern.findall(value[:100_000]):
            label = raw.rstrip(".,;:!?)]}").strip()
            if len(label) < 3 or label in _ENTITY_STOP:
                continue
            normalized = _entity_key(label)
            if normalized not in matches:
                matches[normalized] = label
    return sorted(matches.values(), key=lambda item: (item.casefold(), item))[:max(1, min(limit, 50))]


def build_knowledge_graph(files: list[dict[str, Any]], *, max_nodes: int = 350, max_edges: int = 1200) -> dict[str, Any]:
    """Build a bounded graph with human-readable evidence for every emitted edge."""
    selected = [item for item in files if str(item.get("text", "")).strip() or item.get("category") == "Image"][:max(1, min(max_nodes, 500))]
    terms_by_file: list[set[str]] = []
    entities_by_file: list[set[str]] = []
    entity_labels_by_file: list[dict[str, str]] = []
    nodes: list[dict[str, Any]] = []
    for item in selected:
        topics = set(_topics(f"{item.get('name', '')} {item.get('relative_path', '')} {item.get('text', '')}"))
        entity_labels = extract_entities(f"{item.get('name', '')}\n{item.get('text', '')}")
        entities = set(entity_labels)
        terms_by_file.append(topics)
        entities_by_file.append({_entity_key(entity) for entity in entities})
        entity_labels_by_file.append({_entity_key(entity): entity for entity in entity_labels})
        nodes.append({key: item[key] for key in ("file_id", "folder_id", "folder_name", "name", "relative_path", "category", "modified_at") if key in item})
        nodes[-1]["topics"] = sorted(topics)[:6]
        nodes[-1]["entities"] = sorted(entities, key=lambda item: (item.casefold(), item))[:10]

    postings: dict[str, list[int]] = defaultdict(list)
    topic_document_frequency: Counter[str] = Counter(term for topics in terms_by_file for term in topics)
    topic_weights = {term: math.log(1 + (len(selected) + 1) / (frequency + 1)) for term, frequency in topic_document_frequency.items()}
    for index, (topics, entities) in enumerate(zip(terms_by_file, entities_by_file)):
        for key in (f"t:{term}" for term in topics):
            postings[key].append(index)
        for key in (f"e:{entity}" for entity in entities):
            postings[key].append(index)

    pair_reasons: dict[tuple[int, int], set[str]] = defaultdict(set)
    for key, indices in postings.items():
        for offset, left in enumerate(indices):
            for right in indices[offset + 1:]:
                if len(pair_reasons) >= max_edges * 12 and (left, right) not in pair_reasons:
                    continue
                pair_reasons[(left, right)].add(key)

    edges = []
    for (left, right), shared_keys in pair_reasons.items():
        left_file, right_file = selected[left], selected[right]
        shared_entities = sorted(
            (entity_labels_by_file[left].get(entity) or entity_labels_by_file[right].get(entity) or entity)
            for entity in entities_by_file[left] & entities_by_file[right]
        )
        shared_topics = sorted(terms_by_file[left] & terms_by_file[right])
        same_folder = left_file.get("folder_id") == right_file.get("folder_id")
        if not shared_entities and not shared_topics:
            continue
        topic_union = terms_by_file[left] | terms_by_file[right]
        topic_denominator = sum(topic_weights.get(term, 0.0) for term in topic_union)
        topic_similarity = sum(topic_weights.get(term, 0.0) for term in shared_topics) / max(1e-9, topic_denominator)
        entity_denominator = math.sqrt(max(1, len(entities_by_file[left]) * len(entities_by_file[right])))
        entity_similarity = len(shared_entities) / entity_denominator
        confidence = min(0.99, 0.12 + 0.68 * entity_similarity + 0.28 * topic_similarity + (0.04 if same_folder else 0))
        if not shared_entities and topic_similarity < 0.14:
            continue
        reasons = [*(f"Both mention {label}" for label in shared_entities[:3]), *(f"Shared topic: {term}" for term in shared_topics[:3])]
        if same_folder:
            reasons.append("Both are in the same indexed folder")
        edges.append({
            "source": int(left_file["file_id"]), "target": int(right_file["file_id"]),
            "strength": round(confidence, 3), "confidence": round(confidence, 3),
            "relationship_type": "shared_entity" if shared_entities else "shared_topic",
            "reasons": reasons, "shared_entities": shared_entities[:8], "shared_topics": shared_topics[:8],
            "same_folder": bool(same_folder),
        })
    edges.sort(key=lambda item: (float(item["confidence"]), len(item["shared_entities"]), len(item["shared_topics"])), reverse=True)
    return {"nodes": nodes, "edges": edges[:max(1, min(max_edges, 5000))]}


def _topics(value: str, limit: int = 80) -> list[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "your", "have", "will", "into", "are", "was", "not", "you", "but", "can", "our", "has", "all", "file", "document", "image", "screenshot", "png", "jpg", "pdf", "docx", "http", "https"}
    words = re.findall(r"[\w-]{3,}", value, re.UNICODE)
    counts = Counter(word.casefold() for word in words if word.casefold() not in stop and not word.isdigit())
    return [term for term, _ in counts.most_common(limit)]
