#!/usr/bin/python

# SPDX-FileCopyrightText: 2026 Arcangelo Massari <arcangelo.massari@unibo.it>
#
# SPDX-License-Identifier: ISC

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import BNode, URIRef
from rdflib.plugins.stores.memory import Memory

if TYPE_CHECKING:
    from rdflib.graph import _ContextType, _TriplePatternType, _TripleType
    from rdflib.term import Node


class SkolemStore(Memory):
    """
    An in-memory store that replaces each blank node with an IRI.

    Provenance snapshots identify entities by their IRIs, and a blank node has
    none. Every way of writing to a graph ends in its store, which is why the
    replacement takes place here.
    """

    def __init__(self, domain: str | None = None):
        super().__init__()
        self._domain = domain
        self._iris: dict[BNode, URIRef] = {}

    def iri_of(self, node: Node) -> Node:
        if not isinstance(node, BNode):
            return node
        if node not in self._iris:
            # The label of a blank node is only valid inside its document, and
            # two documents can share it. A new blank node has a unique label.
            self._iris[node] = BNode().skolemize(authority=self._domain)
        return self._iris[node]

    def _known(self, pattern: _TriplePatternType) -> _TriplePatternType:
        s, p, o = pattern
        return self._iris.get(s, s), p, self._iris.get(o, o)  # type: ignore[arg-type]

    def add(
        self, triple: _TripleType, context: _ContextType, quoted: bool = False
    ) -> None:
        s, p, o = triple
        super().add((self.iri_of(s), p, self.iri_of(o)), context, quoted)

    def remove(
        self, triple_pattern: _TriplePatternType, context: _ContextType | None = None
    ) -> None:
        super().remove(self._known(triple_pattern), context)

    def triples(
        self, triple_pattern: _TriplePatternType, context: _ContextType | None = None
    ):
        return super().triples(self._known(triple_pattern), context)
