"""The languages an architecture can be written in.

One package per language, each with its reader, writer, element locations
and text edits:

- ``structurizr``: the Structurizr DSL and workspace JSON
- ``calm``: FINOS CALM

Each reads into the model in :mod:`c4studio.models`, which is all the rest
of c4studio looks at. No language imports another; what two of them need is
in ``shared``.
"""
