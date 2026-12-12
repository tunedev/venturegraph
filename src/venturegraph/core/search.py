from collections.abc import Callable
from dataclasses import dataclass

from venturegraph.core.usage import Usage


@dataclass(frozen=True)
class SearchHit:
    url: str
    title: str


WebSearch = Callable[[str], tuple[list[SearchHit], Usage]]
"""Runs one web search; returns hits and the usage it was billed for."""
