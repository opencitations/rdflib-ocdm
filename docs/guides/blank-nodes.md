<!--
SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>

SPDX-License-Identifier: CC-BY-4.0
-->

# Blank nodes

Provenance snapshots identify entities by their IRIs, and a blank node has none. `OCDMGraph` and `OCDMDataset` therefore replace every blank node that appears as a subject or an object with a new IRI, whether it comes from `add()` or from a parsed document.

The new IRIs are [Skolem IRIs](https://www.w3.org/TR/rdf11-concepts/#section-skolemization), whose path starts with `/.well-known/genid/`. Pass `skolem_domain` to create them under a domain you control. Only the domain is used: a path, such as `/data/` in `https://example.org/data/`, is dropped, because `/.well-known/genid/` must come right after the domain.

```python
from rdflib import BNode, Literal, URIRef
from rdflib_ocdm.ocdm_graph import OCDMGraph

EX = "https://example.org/"
g = OCDMGraph(skolem_domain=EX)
address = BNode()
g.add((URIRef(EX + "ann"), URIRef(EX + "address"), address))
g.add((address, URIRef(EX + "city"), Literal("Rome")))

print(g.value(URIRef(EX + "ann"), URIRef(EX + "address")))
# https://example.org/.well-known/genid/rdflib/N...
```

The graph remembers which IRI replaced the blank node in `address`. The program can therefore keep using that variable to find, add, or remove statements. For example, `g.value(address, URIRef(EX + "city"))` returns `Rome`.

The replacement can be reversed. `g.de_skolemize()` returns a copy of the graph with blank nodes in place of the IRIs. An `OCDMDataset` needs one call for each of its graphs, as in `dataset.graph(name).de_skolemize()`, because a call on the whole dataset copies only the default graph.

`parse()` replaces blank nodes in memory, but the file still contains them, and they would receive different IRIs the next time it is parsed. To write the IRIs to the file, save the graph right after parsing it:

```python
from rdflib_ocdm.ocdm_graph import OCDMGraph

g = OCDMGraph(skolem_domain="https://example.org/")
g.parse("data.ttl")
g.serialize("data.ttl")
```
