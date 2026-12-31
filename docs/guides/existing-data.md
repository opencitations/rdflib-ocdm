<!--
SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>

SPDX-License-Identifier: CC-BY-4.0
-->

# Working with existing data

When working with pre-existing RDF data, you need to establish a baseline from which changes can be tracked. `preexisting_finished()` marks the current graph state as that baseline and creates an initial provenance snapshot for each entity. When you later call `generate_provenance()`, the system computes the delta between the baseline and the current state, recording exactly what changed, when, and by whom. Without calling `preexisting_finished()`, all triples are treated as newly created.

```python
from rdflib import Literal, URIRef
from rdflib_ocdm.counter_handler.in_memory_counter_handler import InMemoryCounterHandler
from rdflib_ocdm.ocdm_graph import OCDMGraph

g = OCDMGraph(InMemoryCounterHandler())
g.parse("existing_data.ttl", format="turtle")

resp_agent = URIRef("https://orcid.org/0000-0002-8420-0696")
primary_source = URIRef("https://example.org/data-source")
g.preexisting_finished(resp_agent=resp_agent, primary_source=primary_source)

g.add(
    (
        URIRef("https://example.org/resource"),
        URIRef("http://purl.org/dc/terms/description"),
        Literal("Updated description"),
    ),
    resp_agent=resp_agent,
    primary_source=primary_source,
)

g.generate_provenance()

prov_graphs = g.get_provenance_graphs()
```

For working with SPARQL endpoints, `Reader.import_entities_from_triplestore()` imports entities from a triplestore into an `OCDMGraph` or `OCDMDataset`, while `Storer.upload_all()` pushes graph changes back as batched update queries.
