#!/usr/bin/python

# SPDX-FileCopyrightText: 2016 Silvio Peroni <essepuntato@gmail.com>
# SPDX-FileCopyrightText: 2023-2026 Arcangelo Massari <arcangelo.massari@unibo.it>
#
# SPDX-License-Identifier: ISC

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from typing import Tuple

    from rdflib.compare import IsomorphicGraph

    from rdflib_ocdm.ocdm_graph import OCDMGraphCommons

from rdflib import Dataset, Graph, URIRef
from rdflib.compare import graph_diff, to_isomorphic

from rdflib_ocdm.graph_utils import _extract_graph_iri
from rdflib_ocdm.support import get_entity_subgraph


def get_delete_query(
    data: Dataset | Graph, graph_iri: URIRef | None = None
) -> Tuple[str, int]:
    num_of_statements: int = len(data)
    if num_of_statements <= 0:
        return "", 0
    else:
        statements: str = data.serialize(format="nt11").replace("\n", "")
        if graph_iri:
            delete_string: str = (
                f"DELETE DATA {{ GRAPH <{graph_iri}> {{ {statements} }} }}"
            )
        else:
            delete_string: str = f"DELETE DATA {{ {statements} }}"
        return delete_string, num_of_statements


def get_insert_query(
    data: Dataset | Graph, graph_iri: URIRef | None = None
) -> Tuple[str, int]:
    num_of_statements: int = len(data)
    if num_of_statements <= 0:
        return "", 0
    else:
        statements: str = data.serialize(format="nt11").replace("\n", "")
        if graph_iri:
            insert_string: str = (
                f"INSERT DATA {{ GRAPH <{graph_iri}> {{ {statements} }} }}"
            )
        else:
            insert_string: str = f"INSERT DATA {{ {statements} }}"
        return insert_string, num_of_statements


@dataclass
class EntityChanges:
    graph_iri: URIRef | None
    removed: Dataset | Graph
    added: Dataset | Graph


def _as_graph(data: Dataset | Graph) -> Graph:
    if not isinstance(data, Dataset):
        return data
    graph = Graph()
    for s, p, o, _ in data.quads((None, None, None, None)):
        graph.add((s, p, o))
    return graph


def get_entity_changes(
    a_set: OCDMGraphCommons | Dataset | Graph,
    entity: URIRef,
    entity_type: str = "graph",
) -> EntityChanges:
    to_be_deleted: bool = False
    preexisting_graph: Dataset | Graph = Dataset()
    graph_iri: URIRef | None = None

    if entity_type == "graph":
        assert hasattr(a_set, "entity_index") and hasattr(a_set, "preexisting_graph")
        graph_set = cast("OCDMGraphCommons", a_set)
        to_be_deleted = (
            graph_set.entity_index[entity]["to_be_deleted"]
            if entity in graph_set.entity_index
            else False
        )
        preexisting_graph = get_entity_subgraph(graph_set.preexisting_graph, entity)

    if isinstance(a_set, Dataset):
        if hasattr(a_set, "entity_index") and entity in a_set.entity_index:  # type: ignore[operator]
            graph_iri = a_set.entity_index[entity].get("graph_iri")  # type: ignore[union-attr]
        else:
            graph_iri = _extract_graph_iri(a_set, entity)

    if to_be_deleted:
        return EntityChanges(graph_iri, preexisting_graph, Graph())
    assert isinstance(a_set, (Graph, Dataset))
    preexisting_iso: IsomorphicGraph = to_isomorphic(_as_graph(preexisting_graph))
    current_iso: IsomorphicGraph = to_isomorphic(
        _as_graph(get_entity_subgraph(a_set, entity))
    )
    if preexisting_iso == current_iso:
        return EntityChanges(graph_iri, Graph(), Graph())
    _, in_first, in_second = graph_diff(preexisting_iso, current_iso)
    return EntityChanges(graph_iri, in_first, in_second)


def get_update_query(
    a_set: OCDMGraphCommons | Dataset | Graph,
    entity: URIRef,
    entity_type: str = "graph",
) -> Tuple[str, int, int]:
    changes = get_entity_changes(a_set, entity, entity_type)
    delete_string, removed_triples = get_delete_query(
        changes.removed, changes.graph_iri
    )
    insert_string, added_triples = get_insert_query(changes.added, changes.graph_iri)
    if delete_string != "" and insert_string != "":
        return delete_string + "; " + insert_string, added_triples, removed_triples
    elif delete_string != "":
        return delete_string, 0, removed_triples
    elif insert_string != "":
        return insert_string, added_triples, 0
    else:
        return "", 0, 0
