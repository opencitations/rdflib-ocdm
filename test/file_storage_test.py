# SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>
#
# SPDX-License-Identifier: ISC

from pathlib import Path
from unittest.mock import patch

import pytest
from rdflib import Dataset, Graph, Literal, URIRef

from rdflib_ocdm.counter_handler.in_memory_counter_handler import InMemoryCounterHandler
from rdflib_ocdm.ocdm_graph import OCDMDataset, OCDMGraph
from rdflib_ocdm.reader import Reader
from rdflib_ocdm.storer import Storer

ENTITY = URIRef("https://example.org/br/1")
OTHER = URIRef("https://example.org/br/2")
TITLE = URIRef("http://purl.org/dc/terms/title")
GRAPH_IRI = URIRef("https://example.org/br/")
AGENT = URIRef("https://orcid.org/0000-0002-8420-0696")


def _new_graph() -> OCDMGraph:
    graph = OCDMGraph(InMemoryCounterHandler())
    graph.preexisting_finished(AGENT)
    return graph


def _new_dataset() -> OCDMDataset:
    dataset = OCDMDataset(InMemoryCounterHandler())
    dataset.preexisting_finished(AGENT)
    return dataset


def test_import_entities_from_graph():
    source = Graph()
    source.add((ENTITY, TITLE, Literal("First")))
    source.add((OTHER, TITLE, Literal("Second")))
    graph = OCDMGraph()
    Reader.import_entities_from_graph(graph, source, [ENTITY])
    assert set(graph) == {(ENTITY, TITLE, Literal("First"))}


def test_import_entities_from_dataset_keeps_graphs():
    source = Dataset()
    source.add((ENTITY, TITLE, Literal("First"), source.graph(GRAPH_IRI)))
    dataset = OCDMDataset()
    Reader.import_entities_from_graph(dataset, source, [ENTITY])
    assert list(dataset.quads()) == [(ENTITY, TITLE, Literal("First"), GRAPH_IRI)]


def test_import_entities_from_graph_without_matches():
    graph = OCDMGraph()
    Reader.import_entities_from_graph(graph, Graph(), [ENTITY])
    assert len(graph) == 0


def test_import_into_dataset_requires_a_dataset():
    with pytest.raises(TypeError):
        Reader.import_entities_from_graph(OCDMDataset(), Graph(), [ENTITY])


def test_apply_creates_modifies_and_deletes():
    target = Graph()
    graph = _new_graph()
    graph.add((ENTITY, TITLE, Literal("First")))
    graph.add((OTHER, TITLE, Literal("Other")))
    Storer(graph).apply(target)
    assert len(target) == 2

    graph.commit_changes()
    graph.preexisting_finished(AGENT)
    graph.remove((ENTITY, TITLE, Literal("First")))
    graph.add((ENTITY, TITLE, Literal("Changed")))
    graph.mark_as_deleted(OTHER)
    graph.remove((OTHER, TITLE, Literal("Other")))
    Storer(graph).apply(target)
    assert set(target) == {(ENTITY, TITLE, Literal("Changed"))}


def test_apply_writes_named_graphs():
    target = Dataset()
    dataset = _new_dataset()
    dataset.add((ENTITY, TITLE, Literal("First"), dataset.graph(GRAPH_IRI)))
    Storer(dataset).apply(target)
    assert list(target.quads()) == [(ENTITY, TITLE, Literal("First"), GRAPH_IRI)]


def test_store_file_round_trip(tmp_path: Path):
    path = tmp_path / "data.ttl"
    graph = _new_graph()
    graph.add((ENTITY, TITLE, Literal("First")))
    graph.generate_provenance()
    Storer(graph).store_file(path)
    Storer(graph.provenance).store_file(tmp_path / "prov.trig")
    graph.commit_changes()
    graph.preexisting_finished(AGENT)

    graph.remove((ENTITY, TITLE, Literal("First")))
    graph.add((ENTITY, TITLE, Literal("Changed")))
    graph.generate_provenance()
    Storer(graph).store_file(path)
    Storer(graph.provenance).store_file(tmp_path / "prov.trig")

    stored = Graph().parse(path, format="turtle")
    assert set(stored) == {(ENTITY, TITLE, Literal("Changed"))}
    provenance = Dataset().parse(tmp_path / "prov.trig", format="trig")
    snapshots = {subject for subject, _, _, _ in provenance.quads()}
    assert snapshots == {
        URIRef(f"{ENTITY}/prov/se/1"),
        URIRef(f"{ENTITY}/prov/se/2"),
    }
    assert {str(context) for _, _, _, context in provenance.quads()} == {
        f"{ENTITY}/prov/"
    }


def test_store_file_rejects_unknown_extension(tmp_path: Path):
    with pytest.raises(ValueError, match="Unsupported file extension"):
        Storer(_new_graph()).store_file(tmp_path / "data.json")


def test_store_file_keeps_the_original_when_serialization_fails(tmp_path: Path):
    path = tmp_path / "data.ttl"
    graph = _new_graph()
    graph.add((ENTITY, TITLE, Literal("First")))
    Storer(graph).store_file(path)
    original = path.read_text()
    graph.commit_changes()
    graph.add((ENTITY, TITLE, Literal("Second")))
    with patch.object(Graph, "serialize", side_effect=RuntimeError("disk full")):
        with pytest.raises(RuntimeError):
            Storer(graph).store_file(path)
    assert path.read_text() == original


def test_upload_all_queries_are_unchanged():
    graph = _new_graph()
    graph.add((ENTITY, TITLE, Literal("First")))
    with patch.object(Storer, "_query", return_value=True) as query:
        Storer(graph).upload_all("http://example.org/sparql")
    assert query.call_args.args[0] == (
        "INSERT DATA { <https://example.org/br/1> "
        '<http://purl.org/dc/terms/title> "First" . }'
    )
