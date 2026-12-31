<!--
SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>

SPDX-License-Identifier: CC-BY-4.0
-->

# Working with files

Data and provenance can also live in RDF files. `Reader.import_entities_from_graph()` copies entities from an rdflib `Graph` or `Dataset` into an `OCDMGraph` or `OCDMDataset`. `Storer.store_file()` applies the changes to a file. `Storer.apply()` applies the same changes to a graph in memory.

```python
from pathlib import Path

from rdflib import Graph, URIRef

from rdflib_ocdm.counter_handler.in_memory_counter_handler import InMemoryCounterHandler
from rdflib_ocdm.ocdm_graph import OCDMGraph
from rdflib_ocdm.reader import Reader
from rdflib_ocdm.storer import Storer

resp_agent = URIRef("https://orcid.org/0000-0002-8420-0696")
source = Graph().parse("data.ttl", format="turtle")
g = OCDMGraph(InMemoryCounterHandler())
Reader.import_entities_from_graph(g, source, [URIRef("https://example.org/resource")])
g.preexisting_finished(resp_agent=resp_agent)

# ... change g ...

g.generate_provenance()
Storer(g).store_file(Path("data.ttl"))
Storer(g.provenance).store_file(Path("provenance.trig"))
```
