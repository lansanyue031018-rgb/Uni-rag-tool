"""Wordbook JSON adapter for the generic Graph RAG store."""

from __future__ import annotations

import re
from html import unescape
from typing import Any

from veccore.vectorstores.sqlite_blob import content_hash


SUPPORTED_NODE_TYPES = {
    "Wordbook",
    "Unit",
    "WordEntry",
    "Word",
    "HiddenWord",
    "Sense",
    "ExtraMeaning",
    "Example",
    "Tag",
    "Dictionary",
    "HiddenDictionary",
}

SUPPORTED_EDGE_TYPES = {
    "contains",
    "has_hidden_dictionary",
    "has_word",
    "has_hidden_word",
    "has_sense",
    "has_extra_meaning",
    "has_example",
    "tagged_as",
    "links_to",
    "linklink_plus",
}

HTML_TAG_RE = re.compile(r"<[^>]+>", re.IGNORECASE | re.DOTALL)
HTML_ATTR_RE = re.compile(
    r"([A-Za-z_:\-][A-Za-z0-9_:\-]*)\s*=\s*([\"'])(.*?)\2",
    re.IGNORECASE | re.DOTALL,
)


def parse_wordbook_json(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert a structured wordbook payload into generic graph nodes and edges."""
    if not isinstance(payload, dict):
        raise ValueError("wordbook payload must be a JSON object")
    if isinstance(payload.get("dictionary"), dict):
        return _parse_linklink_export(payload)

    wordbook = _object(payload.get("wordbook")) or {
        "id": payload.get("wordbook_id") or payload.get("id") or payload.get("name"),
        "name": payload.get("wordbook_name") or payload.get("name") or "Wordbook",
    }
    wordbook_name = _text(wordbook.get("name")) or "Wordbook"
    wordbook_key = _text(wordbook.get("id")) or wordbook_name
    wordbook_id = _node_id("wordbook", wordbook_key)
    source_app = _text(payload.get("source_app")) or "wordbook_json"

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    def add_node(
        *,
        node_id: str,
        name: str,
        node_type: str,
        properties: dict[str, Any],
    ) -> None:
        if node_type not in SUPPORTED_NODE_TYPES:
            raise ValueError(f"unsupported wordbook node type: {node_type}")
        nodes.append(
            {
                "node_id": node_id,
                "name": name,
                "type": node_type,
                "properties": {
                    "domain": "wordbook",
                    "source_type": "wordbook_json",
                    "source_app": source_app,
                    **properties,
                },
            }
        )

    def add_edge(
        *,
        source_node_id: str,
        target_node_id: str,
        relation_type: str,
        evidence: str = "",
        confidence: float = 1.0,
        properties: dict[str, Any] | None = None,
    ) -> None:
        if relation_type not in SUPPORTED_EDGE_TYPES:
            raise ValueError(f"unsupported wordbook edge type: {relation_type}")
        edges.append(
            {
                "edge_id": _edge_id(source_node_id, relation_type, target_node_id),
                "source_node_id": source_node_id,
                "target_node_id": target_node_id,
                "relation_type": relation_type,
                "evidence": evidence,
                "confidence": confidence,
                "properties": {
                    "domain": "wordbook",
                    "source_type": "wordbook_json",
                    "source_app": source_app,
                    **(properties or {}),
                },
            }
        )

    add_node(
        node_id=wordbook_id,
        name=wordbook_name,
        node_type="Wordbook",
        properties={
            "book_id": wordbook_key,
            "virtual_path": f"wordbooks/{_path_part(wordbook_name)}",
            "raw": wordbook,
        },
    )

    units = _units_from_payload(payload)
    if not units:
        units = [{"id": "default", "name": "Default", "entries": _entries_from_payload(payload)}]

    for unit_index, unit in enumerate(units, start=1):
        unit_name = _text(unit.get("name")) or f"Unit {unit_index}"
        unit_key = _text(unit.get("id")) or unit_name
        unit_id = _node_id("unit", wordbook_key, unit_key)
        unit_path = f"wordbooks/{_path_part(wordbook_name)}/{_path_part(unit_name)}"
        add_node(
            node_id=unit_id,
            name=unit_name,
            node_type="Unit",
            properties={
                "book_id": wordbook_key,
                "unit_id": unit_key,
                "virtual_path": unit_path,
                "raw": {key: value for key, value in unit.items() if key != "entries"},
            },
        )
        add_edge(
            source_node_id=wordbook_id,
            target_node_id=unit_id,
            relation_type="contains",
            evidence=f"{wordbook_name} contains {unit_name}.",
            properties={"virtual_path": unit_path, "book_id": wordbook_key, "unit_id": unit_key},
        )

        for entry_index, entry in enumerate(_entries_from_payload(unit), start=1):
            _append_entry_graph(
                entry=entry,
                entry_index=entry_index,
                wordbook_key=wordbook_key,
                wordbook_name=wordbook_name,
                unit_key=unit_key,
                unit_name=unit_name,
                unit_id=unit_id,
                unit_path=unit_path,
                add_node=add_node,
                add_edge=add_edge,
            )

    return {
        "nodes": _dedupe_by_id(nodes, "node_id"),
        "edges": _dedupe_by_id(edges, "edge_id"),
        "report": {
            "node_types": sorted(SUPPORTED_NODE_TYPES),
            "edge_types": sorted(SUPPORTED_EDGE_TYPES),
        },
    }


def _parse_linklink_export(payload: dict[str, Any]) -> dict[str, Any]:
    source_app = _text(payload.get("source_app")) or "wordbook_json"
    dictionary = _object(payload.get("dictionary"))
    if not dictionary:
        raise ValueError("dictionary must be a JSON object")

    main_name = _dict_name(dictionary, "Wordbook")
    main_key = _text(dictionary.get("dictId") or dictionary.get("id") or dictionary.get("dictKey")) or main_name
    hidden_dictionaries = _object_list(payload.get("linkedHiddenDictionaries"))

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    dictionary_nodes: list[dict[str, Any]] = []
    link_key_to_entry: dict[str, dict[str, str]] = {}

    def add_node(
        *,
        node_id: str,
        name: str,
        node_type: str,
        properties: dict[str, Any],
    ) -> None:
        if node_type not in SUPPORTED_NODE_TYPES:
            raise ValueError(f"unsupported wordbook node type: {node_type}")
        nodes.append(
            {
                "node_id": node_id,
                "name": name,
                "type": node_type,
                "properties": {
                    "domain": "wordbook",
                    "source_type": "linklink_export",
                    "source_app": source_app,
                    **properties,
                },
            }
        )

    def add_edge(
        *,
        source_node_id: str,
        target_node_id: str,
        relation_type: str,
        evidence: str = "",
        confidence: float = 1.0,
        properties: dict[str, Any] | None = None,
        edge_id: str | None = None,
    ) -> None:
        if relation_type not in SUPPORTED_EDGE_TYPES:
            raise ValueError(f"unsupported wordbook edge type: {relation_type}")
        edges.append(
            {
                "edge_id": edge_id or _edge_id(source_node_id, relation_type, target_node_id),
                "source_node_id": source_node_id,
                "target_node_id": target_node_id,
                "relation_type": relation_type,
                "evidence": evidence,
                "confidence": confidence,
                "properties": {
                    "domain": "wordbook",
                    "source_type": "linklink_export",
                    "source_app": source_app,
                    **(properties or {}),
                },
            }
        )

    all_dictionaries = [
        {
            "dictionary": dictionary,
            "name": main_name,
            "key": main_key,
            "node_type": "Dictionary",
            "is_hidden": False,
            "hidden_kind": "",
            "index": 0,
        }
    ]
    for index, hidden_dict in enumerate(hidden_dictionaries, start=1):
        hidden_name = _dict_name(hidden_dict, f"Hidden Dictionary {index}")
        hidden_key = (
            _text(hidden_dict.get("dictId") or hidden_dict.get("id") or hidden_dict.get("dictKey"))
            or f"{main_key}:hidden:{index}:{hidden_name}"
        )
        all_dictionaries.append(
            {
                "dictionary": hidden_dict,
                "name": hidden_name,
                "key": hidden_key,
                "node_type": "HiddenDictionary",
                "is_hidden": True,
                "hidden_kind": _text(hidden_dict.get("hiddenKind")),
                "index": index,
            }
        )

    main_dict_node_id = _node_id("dictionary", main_key)
    for dict_info in all_dictionaries:
        dict_obj = _object(dict_info["dictionary"])
        dict_name = str(dict_info["name"])
        dict_key = str(dict_info["key"])
        is_hidden = bool(dict_info["is_hidden"])
        hidden_kind = str(dict_info["hidden_kind"])
        dict_node_id = (
            main_dict_node_id
            if not is_hidden
            else _node_id("hidden_dictionary", main_key, dict_key, dict_info["index"])
        )
        dict_virtual_path = _dict_virtual_path(main_name, dict_name, is_hidden)
        dictionary_nodes.append(
            {
                "node_id": dict_node_id,
                "name": dict_name,
                "key": dict_key,
                "is_hidden": is_hidden,
                "hidden_kind": hidden_kind,
                "virtual_path": dict_virtual_path,
                "dictionary": dict_obj,
            }
        )
        add_node(
            node_id=dict_node_id,
            name=dict_name,
            node_type=str(dict_info["node_type"]),
            properties={
                "book_id": main_key,
                "book_name": main_name,
                "dict_key": dict_key,
                "dict_name": dict_name,
                "is_hidden_dictionary": is_hidden,
                "hidden_kind": hidden_kind,
                "owner_dict_refs": dict_obj.get("ownerDictRefs") or [],
                "virtual_path": dict_virtual_path,
                "raw": _dict_without_words(dict_obj),
            },
        )
        if is_hidden:
            add_edge(
                source_node_id=main_dict_node_id,
                target_node_id=dict_node_id,
                relation_type="has_hidden_dictionary",
                evidence=f"{main_name} has hidden dictionary {dict_name}.",
                properties={
                    "book_id": main_key,
                    "dict_key": dict_key,
                    "hidden_kind": hidden_kind,
                    "virtual_path": dict_virtual_path,
                },
            )

    for dict_node in dictionary_nodes:
        dict_obj = _object(dict_node["dictionary"])
        for entry_index, entry in enumerate(_entries_from_payload(dict_obj), start=1):
            word = _word_text(entry)
            if not word:
                continue
            link_key = _text(entry.get("linkKey") or entry.get("link_key"))
            entry_key = link_key or _text(entry.get("id") or entry.get("entry_id")) or f"{dict_node['key']}:{entry_index}:{word}"
            entry_id = _entry_node_id(entry_key)
            entry_path = f"{dict_node['virtual_path']}/{_path_part(word)}"
            link_scope = "linkplus-hidden" if dict_node["is_hidden"] else "main"
            link_key_to_entry[entry_key] = {
                "node_id": entry_id,
                "word": word,
                "dict_name": str(dict_node["name"]),
                "link_scope": link_scope,
            }
            add_node(
                node_id=entry_id,
                name=word,
                node_type="WordEntry",
                properties={
                    "book_id": main_key,
                    "book_name": main_name,
                    "dict_key": str(dict_node["key"]),
                    "dict_name": str(dict_node["name"]),
                    "entry_id": entry_key,
                    "linkKey": link_key,
                    "is_hidden_entry": bool(dict_node["is_hidden"]),
                    "hidden_kind": str(dict_node["hidden_kind"]),
                    "definition": _text(entry.get("definition")),
                    "example": _text(entry.get("example")),
                    "pronunciation": _text(entry.get("pronunciation") or entry.get("phonetic")),
                    "virtual_path": entry_path,
                    "raw": entry,
                },
            )
            add_edge(
                source_node_id=str(dict_node["node_id"]),
                target_node_id=entry_id,
                relation_type="contains",
                evidence=f"{dict_node['name']} contains {word}.",
                properties={
                    "book_id": main_key,
                    "dict_key": str(dict_node["key"]),
                    "linkKey": link_key,
                    "virtual_path": entry_path,
                },
            )

    for dict_node in dictionary_nodes:
        dict_obj = _object(dict_node["dictionary"])
        for entry_index, entry in enumerate(_entries_from_payload(dict_obj), start=1):
            source_word = _word_text(entry)
            if not source_word:
                continue
            source_link_key = _text(entry.get("linkKey") or entry.get("link_key"))
            source_entry_key = (
                source_link_key
                or _text(entry.get("id") or entry.get("entry_id"))
                or f"{dict_node['key']}:{entry_index}:{source_word}"
            )
            source_entry = link_key_to_entry.get(source_entry_key)
            if not source_entry:
                continue
            source_entry_id = source_entry["node_id"]
            for field_name, html_text in _html_fields(entry):
                for link_index, link in enumerate(_extract_link_refs(html_text), start=1):
                    target_key = link.get("data-link-word-key", "")
                    target_entry = link_key_to_entry.get(target_key)
                    if not target_entry:
                        continue
                    display_text = link.get("data-link-display-text", "")
                    link_scope = link.get("data-link-scope", "")
                    relation_type = "linklink_plus" if "linkplus" in link_scope.lower() else "links_to"
                    edge_label = display_text or target_entry["word"] or target_key
                    add_edge(
                        source_node_id=source_entry_id,
                        target_node_id=target_entry["node_id"],
                        relation_type=relation_type,
                        evidence=f"{source_word} links to {edge_label}.",
                        properties={
                            "from_link_key": source_entry_key,
                            "to_link_key": target_key,
                            "edge_label": edge_label,
                            "display_text": display_text,
                            "link_scope": link_scope,
                            "source_field": field_name,
                            "source_word": source_word,
                            "target_word": target_entry["word"],
                            "source_dict_name": str(dict_node["name"]),
                            "target_dict_name": target_entry["dict_name"],
                        },
                        edge_id=_edge_id(
                            source_entry_id,
                            relation_type,
                            target_entry["node_id"],
                            field_name,
                            link_index,
                            target_key,
                        ),
                    )
                for extra_index, extra in enumerate(_extract_extra_refs(html_text), start=1):
                    extra_word = extra.get("data-extra-word", "")
                    if not extra_word:
                        continue
                    extra_id = _node_id("extra", source_entry_key, field_name, extra_index, extra_word)
                    extra_def = extra.get("data-extra-def", "")
                    add_node(
                        node_id=extra_id,
                        name=extra_word,
                        node_type="ExtraMeaning",
                        properties={
                            "entry_id": source_entry_key,
                            "source_word": source_word,
                            "source_field": field_name,
                            "extra_word": extra_word,
                            "extra_definition": extra_def,
                            "extra_definition_text": _strip_html(extra_def),
                            "virtual_path": f"{source_entry_id}/extra/{field_name}/{extra_index}",
                        },
                    )
                    add_edge(
                        source_node_id=source_entry_id,
                        target_node_id=extra_id,
                        relation_type="has_extra_meaning",
                        evidence=f"{source_word} has inline extra meaning {extra_word}.",
                        properties={
                            "from_link_key": source_entry_key,
                            "source_field": field_name,
                            "edge_label": extra_word,
                        },
                    )

    return {
        "nodes": _dedupe_by_id(nodes, "node_id"),
        "edges": _dedupe_by_id(edges, "edge_id"),
        "report": {
            "node_types": sorted(SUPPORTED_NODE_TYPES),
            "edge_types": sorted(SUPPORTED_EDGE_TYPES),
            "parser_mode": "linklink_export",
        },
    }


def _append_entry_graph(
    *,
    entry: dict[str, Any],
    entry_index: int,
    wordbook_key: str,
    wordbook_name: str,
    unit_key: str,
    unit_name: str,
    unit_id: str,
    unit_path: str,
    add_node: Any,
    add_edge: Any,
) -> None:
    word = _text(entry.get("word") or entry.get("name") or entry.get("term"))
    if not word:
        raise ValueError("wordbook entry.word is required")

    entry_key = _text(entry.get("entry_id") or entry.get("id")) or f"{unit_key}:{entry_index}:{word}"
    entry_id = _node_id("entry", wordbook_key, unit_key, entry_key)
    word_id = _node_id("word", _normalize_word(word))
    entry_path = f"{unit_path}/{_path_part(word)}"

    add_node(
        node_id=entry_id,
        name=word,
        node_type="WordEntry",
        properties={
            "book_id": wordbook_key,
            "book_name": wordbook_name,
            "unit_id": unit_key,
            "unit_name": unit_name,
            "entry_id": entry_key,
            "virtual_path": entry_path,
            "part_of_speech": _text(entry.get("part_of_speech") or entry.get("pos")),
            "raw": entry,
        },
    )
    add_node(
        node_id=word_id,
        name=word,
        node_type="Word",
        properties={
            "normalized_word": _normalize_word(word),
            "virtual_path": f"{entry_path}/word",
        },
    )
    add_edge(
        source_node_id=unit_id,
        target_node_id=entry_id,
        relation_type="contains",
        evidence=f"{unit_name} contains {word}.",
        properties={"virtual_path": entry_path, "book_id": wordbook_key, "unit_id": unit_key},
    )
    add_edge(
        source_node_id=entry_id,
        target_node_id=word_id,
        relation_type="has_word",
        evidence=f"{word} is the visible word for this entry.",
        properties={"virtual_path": f"{entry_path}/word"},
    )

    for hidden_index, hidden in enumerate(_list_values(entry, "hidden_word", "hidden_words"), start=1):
        hidden_text = _item_text(hidden)
        if not hidden_text:
            continue
        hidden_id = _node_id("hidden", entry_id, hidden_index, hidden_text)
        add_node(
            node_id=hidden_id,
            name=hidden_text,
            node_type="HiddenWord",
            properties={
                "entry_id": entry_key,
                "virtual_path": f"{entry_path}/hidden/{hidden_index}",
                "raw": hidden,
            },
        )
        add_edge(
            source_node_id=entry_id,
            target_node_id=hidden_id,
            relation_type="has_hidden_word",
            evidence=f"{word} has hidden word pattern {hidden_text}.",
            properties={"virtual_path": f"{entry_path}/hidden/{hidden_index}"},
        )

    for sense_index, sense in enumerate(_list_values(entry, "sense", "senses", "meaning", "meanings"), start=1):
        sense_text = _item_text(sense)
        if not sense_text:
            continue
        sense_id = _node_id("sense", entry_id, sense_index, sense_text)
        add_node(
            node_id=sense_id,
            name=sense_text,
            node_type="Sense",
            properties={
                "entry_id": entry_key,
                "virtual_path": f"{entry_path}/senses/{sense_index}",
                "raw": sense,
            },
        )
        add_edge(
            source_node_id=entry_id,
            target_node_id=sense_id,
            relation_type="has_sense",
            evidence=f"{word} has sense: {sense_text}",
            properties={"virtual_path": f"{entry_path}/senses/{sense_index}"},
        )

    for extra_index, extra in enumerate(_list_values(entry, "extra_meaning", "extra_meanings"), start=1):
        extra_text = _item_text(extra)
        if not extra_text:
            continue
        extra_id = _node_id("extra", entry_id, extra_index, extra_text)
        add_node(
            node_id=extra_id,
            name=extra_text,
            node_type="ExtraMeaning",
            properties={
                "entry_id": entry_key,
                "virtual_path": f"{entry_path}/extra_meanings/{extra_index}",
                "raw": extra,
            },
        )
        add_edge(
            source_node_id=entry_id,
            target_node_id=extra_id,
            relation_type="has_extra_meaning",
            evidence=f"{word} has extra meaning: {extra_text}",
            properties={"virtual_path": f"{entry_path}/extra_meanings/{extra_index}"},
        )

    for example_index, example in enumerate(_list_values(entry, "example", "examples"), start=1):
        example_text = _item_text(example, preferred=("text", "sentence", "example"))
        if not example_text:
            continue
        example_id = _node_id("example", entry_id, example_index, example_text)
        add_node(
            node_id=example_id,
            name=example_text,
            node_type="Example",
            properties={
                "entry_id": entry_key,
                "translation": _text(_object(example).get("translation")) if isinstance(example, dict) else "",
                "virtual_path": f"{entry_path}/examples/{example_index}",
                "raw": example,
            },
        )
        add_edge(
            source_node_id=entry_id,
            target_node_id=example_id,
            relation_type="has_example",
            evidence=f"{word} example: {example_text}",
            properties={"virtual_path": f"{entry_path}/examples/{example_index}"},
        )

    for tag in _list_values(entry, "tag", "tags"):
        tag_text = _item_text(tag)
        if not tag_text:
            continue
        tag_id = _node_id("tag", _normalize_word(tag_text))
        add_node(
            node_id=tag_id,
            name=tag_text,
            node_type="Tag",
            properties={
                "normalized_tag": _normalize_word(tag_text),
                "virtual_path": f"wordbooks/_tags/{_path_part(tag_text)}",
            },
        )
        add_edge(
            source_node_id=entry_id,
            target_node_id=tag_id,
            relation_type="tagged_as",
            evidence=f"{word} is tagged as {tag_text}.",
            properties={"virtual_path": entry_path},
        )


def _units_from_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    units = payload.get("units")
    if isinstance(units, list):
        return [_object(item) for item in units if _object(item)]
    unit = _object(payload.get("unit"))
    return [unit] if unit else []


def _entries_from_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    entries = payload.get("entries") or payload.get("words") or []
    if not isinstance(entries, list):
        return []
    return [_object(item) for item in entries if _object(item)]


def _object_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [_object(item) for item in value if _object(item)]


def _dict_name(payload: dict[str, Any], fallback: str) -> str:
    return (
        _text(
            payload.get("dictName")
            or payload.get("dictionaryName")
            or payload.get("wordbook_name")
            or payload.get("name")
            or payload.get("title")
        )
        or fallback
    )


def _dict_without_words(payload: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if key != "words"}


def _dict_virtual_path(main_name: str, dict_name: str, is_hidden: bool) -> str:
    if is_hidden:
        return f"wordbooks/{_path_part(main_name)}/hidden-dictionaries/{_path_part(dict_name)}"
    return f"wordbooks/{_path_part(main_name)}"


def _word_text(entry: dict[str, Any]) -> str:
    return _text(
        entry.get("word")
        or entry.get("name")
        or entry.get("term")
        or entry.get("text")
        or entry.get("displayText")
    )


def _html_fields(entry: dict[str, Any]) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []
    for key, value in entry.items():
        if isinstance(value, str) and ("data-link-word-key" in value or "data-extra-word" in value):
            fields.append((str(key), value))
    return fields


def _extract_link_refs(html_text: str) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    for tag_match in HTML_TAG_RE.finditer(html_text):
        attrs = _html_attrs(tag_match.group(0))
        if attrs.get("data-link-word-key"):
            refs.append(attrs)
    return refs


def _extract_extra_refs(html_text: str) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    for tag_match in HTML_TAG_RE.finditer(html_text):
        attrs = _html_attrs(tag_match.group(0))
        if attrs.get("data-extra-word"):
            refs.append(attrs)
    return refs


def _html_attrs(tag: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for match in HTML_ATTR_RE.finditer(tag):
        attrs[match.group(1).lower()] = unescape(match.group(3)).strip()
    return attrs


def _strip_html(value: str) -> str:
    text = HTML_TAG_RE.sub(" ", value)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _list_values(payload: dict[str, Any], *keys: str) -> list[Any]:
    for key in keys:
        if key in payload:
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if value is None or value == "":
                return []
            return [value]
    return []


def _item_text(item: Any, *, preferred: tuple[str, ...] = ("text", "value", "name", "meaning")) -> str:
    if isinstance(item, dict):
        for key in preferred:
            text = _text(item.get(key))
            if text:
                return text
        return ""
    return _text(item)


def _object(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _normalize_word(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z]+", "_", value.strip().lower()).strip("_")
    return cleaned[:48] if cleaned else ""


def _id_part(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z]+", "_", value.strip().lower()).strip("_")
    if not cleaned:
        return content_hash(value)[:12]
    if len(cleaned) <= 80:
        return cleaned
    return f"{cleaned[:64]}_{content_hash(value)[:10]}"


def _path_part(value: str) -> str:
    return _slug(value) or content_hash(value)[:10]


def _node_id(prefix: str, *parts: Any) -> str:
    raw = ":".join(_text(part) for part in parts if _text(part))
    slug = _slug(raw)
    digest = content_hash(f"{prefix}:{raw}")[:12]
    if slug:
        return f"wordbook_{prefix}_{slug}_{digest}"
    return f"wordbook_{prefix}_{digest}"


def _entry_node_id(entry_key: str) -> str:
    return f"wordbook_entry_{_id_part(entry_key)}"


def _edge_id(source_node_id: str, relation_type: str, target_node_id: str, *parts: Any) -> str:
    raw = ":".join([source_node_id, relation_type, target_node_id, *(_text(part) for part in parts)])
    return f"wordbook_edge_{content_hash(raw)[:16]}"


def _dedupe_by_id(items: list[dict[str, Any]], id_key: str) -> list[dict[str, Any]]:
    deduped: dict[str, dict[str, Any]] = {}
    for item in items:
        deduped[str(item[id_key])] = item
    return list(deduped.values())
