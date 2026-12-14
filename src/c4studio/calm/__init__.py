"""FINOS CALM architectures as a c4studio source format.

``document`` holds the typed document, ``locator`` maps JSON pointers to
lines, and ``reader`` reads and structurally checks a document. Nothing
here depends on the web app.
"""

from c4studio.calm.document import CalmDocument
from c4studio.calm.reader import CalmReadResult, read_calm, read_calm_file

__all__ = ["CalmDocument", "CalmReadResult", "read_calm", "read_calm_file"]
