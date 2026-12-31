# SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>
#
# SPDX-License-Identifier: ISC

import json
import warnings
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from rdflib_ocdm.counter_handler.in_memory_counter_handler import InMemoryCounterHandler
from rdflib_ocdm.ocdm_graph import OCDMDataset, OCDMGraph
from rdflib_ocdm.query_utils import get_update_query
from rdflib_ocdm.reader import Reader
from rdflib_ocdm.storer import Storer

EX = "https://example.org/"
GENID = EX + ".well-known/genid/"
ANN = URIRef(EX + "ann")
ADDRESS = URIRef(EX + "address")
CITY = URIRef(EX + "city")
GRAPH_IRI = URIRef(EX + "graph/")
AGENT = URIRef("https://orcid.org/0000-0002-8420-0696")
ROME = Literal("Rome")
BOLOGNA = Literal("Bologna")
TWO_ADDRESSES = f"""
    <{ANN}> <{ADDRESS}> [ <{CITY}> "Rome" ], [ <{CITY}> "Rome" ] .
"""
GRAPH_CLASSES = [OCDMGraph, OCDMDataset]


def _nodes(graph: Graph) -> set:
    if isinstance(graph, Dataset):
        return {node for s, _, o, _ in graph.quads() for node in (s, o)}
    return {node for s, _, o in graph for node in (s, o)}


def _entity_in(graph: Graph, city: Literal) -> URIRef:
    statements = graph.quads() if isinstance(graph, Dataset) else graph
    return next(s for s, p, o, *_ in statements if (p, o) == (CITY, city))


def _has_blank_nodes(graph: Graph) -> bool:
    return any(isinstance(node, BNode) for node in _nodes(graph))


@pytest.mark.parametrize("graph_class", GRAPH_CLASSES)
def test_add_replaces_subjects_and_objects(graph_class):
    graph = graph_class(skolem_domain=EX)
    address = BNode()
    graph.add((ANN, ADDRESS, address))
    graph.add((address, CITY, ROME))
    iri = graph.value(ANN, ADDRESS)
    assert iri.startswith(GENID)
    assert _nodes(graph) == {ANN, iri, ROME}
    assert graph.all_entities == {ANN, iri}
    assert set(graph.entity_index) == {ANN, iri}


@pytest.mark.parametrize("graph_class", GRAPH_CLASSES)
def test_the_original_blank_node_still_works(graph_class):
    graph = graph_class()
    address = BNode()
    graph.add((address, CITY, ROME))
    assert (address, CITY, ROME) in graph
    assert graph.value(address, CITY) == ROME
    graph.remove((address, CITY, ROME))
    assert len(graph) == 0


@pytest.mark.parametrize("graph_class", GRAPH_CLASSES)
def test_an_unknown_blank_node_matches_nothing(graph_class):
    graph = graph_class()
    graph.add((BNode(), CITY, ROME))
    assert graph.value(BNode(), CITY) is None
    graph.remove((BNode(), None, None))
    assert len(graph) == 1


@pytest.mark.parametrize("graph_class", GRAPH_CLASSES)
def test_parse_replaces_blank_nodes(graph_class):
    graph = graph_class(skolem_domain=EX)
    graph.parse(data=TWO_ADDRESSES, format="turtle")
    assert not _has_blank_nodes(graph)
    assert len(graph.all_entities) == 3
    graph.preexisting_finished(AGENT)
    graph.generate_provenance()
    assert graph.all_entities == {
        URIRef(str(snapshot).partition("/prov/")[0])
        for snapshot in graph.provenance.res_to_entity
    }


def test_adding_another_graph_replaces_blank_nodes():
    graph = OCDMGraph()
    graph += Graph().parse(data=TWO_ADDRESSES, format="turtle")
    assert len(graph) == 4
    assert not _has_blank_nodes(graph)


def test_parse_named_graphs_replaces_blank_nodes():
    dataset = OCDMDataset()
    dataset.parse(data=f"<{GRAPH_IRI}> {{ {TWO_ADDRESSES} }}", format="trig")
    assert not _has_blank_nodes(dataset)
    assert {graph for _, _, _, graph in dataset.quads()} == {GRAPH_IRI}


def test_documents_that_share_a_label_have_different_nodes():
    document = json.dumps([{"@id": "_:b0", str(CITY): [{"@value": "Rome"}]}])
    entities = set()
    for _ in range(2):
        graph = OCDMGraph()
        graph.parse(data=document, format="json-ld")
        entities |= graph.all_entities
    assert len(entities) == 2


def test_de_skolemize_gives_the_blank_nodes_back():
    graph = OCDMGraph(skolem_domain=EX)
    graph.parse(data=TWO_ADDRESSES, format="turtle")
    source = Graph().parse(data=TWO_ADDRESSES, format="turtle")
    assert isomorphic(graph.de_skolemize(), source)


@pytest.mark.parametrize("graph_class", GRAPH_CLASSES)
def test_identical_nodes_have_separate_histories(graph_class):
    graph = graph_class(InMemoryCounterHandler())
    changed, unchanged = BNode(), BNode()
    context = (GRAPH_IRI,) if graph_class is OCDMDataset else ()
    for address in (changed, unchanged):
        graph.add((ANN, ADDRESS, address, *context))
        graph.add((address, CITY, ROME, *context))
    graph.preexisting_finished(AGENT)

    graph.remove((changed, CITY, ROME, *context))
    graph.add((changed, CITY, BOLOGNA, *context))
    graph.generate_provenance()

    iri = _entity_in(graph, BOLOGNA)
    other = _entity_in(graph, ROME)
    statements = [f'<{iri}> <{CITY}> "{city}" . ' for city in (ROME, BOLOGNA)]
    if context:
        statements = [f"GRAPH <{GRAPH_IRI}> {{ {text} }}" for text in statements]
    removed, added = statements
    query = get_update_query(graph, iri)[0]
    assert "".join(query.split()) == "".join(
        f"DELETE DATA {{ {removed} }}; INSERT DATA {{ {added} }}".split()
    )
    counter = graph.provenance.counter_handler
    assert counter.read_counter(str(iri)) == 2
    assert counter.read_counter(str(other)) == 1


def test_a_copy_of_a_dataset_keeps_its_blank_nodes_and_domain():
    dataset = OCDMDataset(InMemoryCounterHandler(), skolem_domain=EX)
    address = BNode()
    dataset.add((address, CITY, ROME))
    copy = deepcopy(dataset)
    assert copy.value(address, CITY) == ROME
    copy.add((BNode(), CITY, BOLOGNA))
    assert _entity_in(copy, BOLOGNA).startswith(GENID)


def test_changes_reach_a_converted_file(tmp_path: Path):
    path = tmp_path / "data.ttl"
    path.write_text(TWO_ADDRESSES, encoding="utf-8")

    graph = OCDMGraph(InMemoryCounterHandler(), skolem_domain=EX)
    graph.parse(path)
    graph.serialize(path)
    graph.preexisting_finished(AGENT)
    address = graph.value(ANN, ADDRESS)
    graph.remove((address, CITY, ROME))
    graph.add((address, CITY, BOLOGNA))
    graph.generate_provenance()
    Storer(graph).store_file(path)

    stored = Graph().parse(path)
    assert set(stored) == set(graph)
    assert set(stored.objects(None, CITY)) == {ROME, BOLOGNA}


def _response(*rows: dict) -> dict:
    return {"results": {"bindings": list(rows)}}


@patch("rdflib_ocdm.reader.SPARQLWrapper")
def test_import_from_a_quadstore_warns_about_blank_nodes(mock_sparql):
    mock_sparql.return_value.queryAndConvert.return_value = _response(
        {
            "g": {"type": "uri", "value": str(GRAPH_IRI)},
            "s": {"type": "uri", "value": str(ANN)},
            "p": {"type": "uri", "value": str(ADDRESS)},
            "o": {"type": "bnode", "value": "b0"},
        }
    )
    dataset = OCDMDataset(skolem_domain=EX)
    with pytest.warns(UserWarning, match="blank nodes"):
        Reader.import_entities_from_triplestore(dataset, "http://test", [ANN])
    address = next(o for _, _, o, _ in dataset.quads())
    assert isinstance(address, URIRef)
    assert address.startswith(GENID)


@patch("rdflib_ocdm.reader.SPARQLWrapper")
def test_import_from_a_triplestore_warns_about_blank_nodes(mock_sparql):
    mock_sparql.return_value.queryAndConvert.return_value = Graph().add(
        (ANN, ADDRESS, BNode())
    )
    graph = OCDMGraph()
    with pytest.warns(UserWarning, match="blank nodes"):
        Reader.import_entities_from_triplestore(graph, "http://test", [ANN])
    assert not _has_blank_nodes(graph)


def test_import_from_a_graph_warns_only_about_blank_nodes():
    source = Graph().parse(data=TWO_ADDRESSES, format="turtle")
    with pytest.warns(UserWarning, match="blank nodes"):
        Reader.import_entities_from_graph(OCDMGraph(), source, [ANN])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        Reader.import_entities_from_graph(OCDMGraph(), source.skolemize(), [ANN])
