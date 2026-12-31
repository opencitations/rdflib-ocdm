<!--
SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>

SPDX-License-Identifier: CC-BY-4.0
-->

# rdflib-ocdm

rdflib-ocdm extends [RDFLib](https://github.com/RDFLib/rdflib) with provenance tracking based on the [OpenCitations Provenance Model](https://opencitations.net/model).

Its two main classes, `OCDMGraph` and `OCDMDataset`, inherit from RDFLib's `Graph` and `Dataset` respectively. The OCDM layer adds methods for recording who changed what and when.

Calling `generate_provenance()` creates timestamped provenance snapshots for entities whose tracked state changed. Snapshot sequence numbers are managed through counter handler backends (in-memory, filesystem, SQLite, Redis). Unlike [oc_ocdm](https://github.com/opencitations/oc_ocdm), which targets bibliographic data specifically, rdflib-ocdm is domain-agnostic.

## Installation

```bash
pip install rdflib-ocdm
```

## Basic usage

```python
from rdflib import Literal, URIRef
from rdflib_ocdm.counter_handler.in_memory_counter_handler import InMemoryCounterHandler
from rdflib_ocdm.ocdm_graph import OCDMGraph

counter_handler = InMemoryCounterHandler()
g = OCDMGraph(counter_handler)

resp_agent = URIRef("https://orcid.org/0000-0002-8420-0696")
primary_source = URIRef("https://api.crossref.org/")
g.add(
    (
        URIRef("https://example.org/resource"),
        URIRef("http://purl.org/dc/terms/title"),
        Literal("Example Resource"),
    ),
    resp_agent=resp_agent,
    primary_source=primary_source,
)

g.generate_provenance()

print(g.serialize(format="turtle"))

prov = g.get_provenance_graphs()
print(prov.serialize(format="nquads"))
```

## Next steps

- [Working with existing data](guides/existing-data.md): set the baseline from which changes are tracked, and exchange data with a SPARQL endpoint
- [Blank nodes](guides/blank-nodes.md): how blank nodes are replaced with IRIs
- [Working with files](guides/files.md): keep data and provenance in RDF files
