"""Pure-Python document processing used by the Spark job (and unit tests).

Kept free of Spark imports so it can run inside Spark executors, in tests, or in
any other worker without a JVM.
"""

from .chunking import Chunk, chunk_text
from .parsing import ParsedDocument, parse_document

__all__ = ["Chunk", "ParsedDocument", "chunk_text", "parse_document"]
