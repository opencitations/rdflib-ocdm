#!/usr/bin/python

# SPDX-FileCopyrightText: 2023-2026 Arcangelo Massari <arcangelo.massari@unibo.it>
#
# SPDX-License-Identifier: ISC

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from oc_ocdm.support.reporter import Reporter
from rdflib import Dataset, Graph
from SPARQLWrapper import SPARQLWrapper

from rdflib_ocdm.ocdm_graph import OCDMDataset, OCDMGraph, OCDMGraphCommons
from rdflib_ocdm.query_utils import get_entity_changes, get_update_query
from rdflib_ocdm.retry_utils import execute_with_retry

if TYPE_CHECKING:
    from typing import Set

FILE_FORMATS: dict[str, str] = {".ttl": "turtle", ".trig": "trig"}


def _triples(data: Graph):
    if isinstance(data, Dataset):
        return ((s, p, o) for s, p, o, _ in data.quads((None, None, None, None)))
    return iter(data)


class Storer:
    def __init__(
        self,
        abstract_set: OCDMGraphCommons | Graph,
        repok: Reporter | None = None,
        reperr: Reporter | None = None,
        output_format: str = "json-ld",
        zip_output: bool = False,
    ) -> None:
        self.a_set = abstract_set
        supported_formats: Set[str] = {
            "application/n-triples",
            "ntriples",
            "nt",
            "nt11",
            "application/n-quads",
            "nquads",
            "json-ld",
        }
        if output_format not in supported_formats:
            raise ValueError(
                f"Given output_format '{output_format}' is not supported."
                f" Available formats: {supported_formats}."
            )
        else:
            self.output_format: str = output_format
        self.zip_output = zip_output
        if repok is None:
            self.repok: Reporter = Reporter(prefix="[Storer: INFO] ")
        else:
            self.repok: Reporter = repok

        if reperr is None:
            self.reperr: Reporter = Reporter(prefix="[Storer: ERROR] ")
        else:
            self.reperr: Reporter = reperr

    def _query(
        self,
        query_string: str,
        triplestore_url: str,
        base_dir: str | None = None,
        added_statements: int = 0,
        removed_statements: int = 0,
        max_retries: int = 5,
    ) -> bool:
        if query_string != "":
            try:
                # Use the retry utility function with custom error handling
                def execute_query():
                    sparql: SPARQLWrapper = SPARQLWrapper(triplestore_url)
                    sparql.setQuery(query_string)
                    sparql.setMethod("POST")
                    sparql.query().response.read()
                    return True

                execute_with_retry(
                    execute_query, max_retries=max_retries, reporter=self.repok
                )

                self.repok.add_sentence(
                    f"Triplestore updated with {added_statements} added statements and "
                    f"with {removed_statements} removed statements."
                )

                return True
            except ValueError as e:
                # Handle the case when all retries failed
                self.reperr.add_sentence(
                    "[3] Graph was not loaded into the triplestore"
                    f" due to communication problems: {e}"
                )
                if base_dir is not None:
                    tp_err_dir: str = base_dir + os.sep + "tp_err"
                    if not os.path.exists(tp_err_dir):
                        os.makedirs(tp_err_dir)
                    cur_file_err: str = (
                        tp_err_dir
                        + os.sep
                        + datetime.now().strftime(
                            "%Y-%m-%d-%H-%M-%S-%f_not_uploaded.txt"
                        )
                    )
                    with open(cur_file_err, "wt", encoding="utf-8") as f:
                        f.write(query_string)
                return False
        return False

    def _entity_type(self) -> str:
        return "graph" if isinstance(self.a_set, (OCDMGraph, OCDMDataset)) else "prov"

    def apply(self, target: Graph) -> None:
        entity_type = self._entity_type()
        for entity in list(self.a_set.all_entities):  # type: ignore[union-attr]
            changes = get_entity_changes(self.a_set, entity, entity_type)
            destination = (
                target.graph(changes.graph_iri)
                if isinstance(target, Dataset) and changes.graph_iri is not None
                else target
            )
            for triple in _triples(changes.removed):
                destination.remove(triple)
            for triple in _triples(changes.added):
                destination.add(triple)

    def store_file(self, path: Path) -> None:
        if path.suffix not in FILE_FORMATS:
            raise ValueError(
                f"Unsupported file extension '{path.suffix}'."
                f" Available extensions: {sorted(FILE_FORMATS)}."
            )
        file_format = FILE_FORMATS[path.suffix]
        target: Graph = Dataset() if file_format == "trig" else Graph()
        if path.exists():
            target.parse(path, format=file_format)
        self.apply(target)
        temporary = path.with_name(f".{path.name}.tmp")
        with temporary.open("wb") as file:
            target.serialize(file, format=file_format)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(path)

    def upload_all(
        self, triplestore_url: str, base_dir: str | None = None, batch_size: int = 10
    ) -> bool:
        self.repok.new_article()
        self.reperr.new_article()
        if batch_size <= 0:
            batch_size = 10
        query_string: str = ""
        added_statements: int = 0
        removed_statements: int = 0
        skipped_queries: int = 0
        result: bool = True
        entity_type = self._entity_type()
        for idx, entity in enumerate(list(self.a_set.all_entities)):  # type: ignore[union-attr]
            update_query, n_added, n_removed = get_update_query(
                self.a_set, entity, entity_type
            )
            if update_query == "":
                skipped_queries += 1
            else:
                index = idx - skipped_queries
                if index == 0:
                    # First query
                    query_string = update_query
                    added_statements = n_added
                    removed_statements = n_removed
                elif index % batch_size == 0:
                    # batch_size-multiple query
                    result &= self._query(
                        query_string,
                        triplestore_url,
                        base_dir,
                        added_statements,
                        removed_statements,
                    )
                    query_string = update_query
                    added_statements = n_added
                    removed_statements = n_removed
                else:
                    # Accumulated query
                    query_string += " ; " + update_query
                    added_statements += n_added
                    removed_statements += n_removed
        if query_string != "":
            result &= self._query(
                query_string,
                triplestore_url,
                base_dir,
                added_statements,
                removed_statements,
            )
        return result
