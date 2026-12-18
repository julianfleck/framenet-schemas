# framenet_schemas

Unofficial. Not affiliated with or endorsed by the FrameNet project at ICSI Berkeley.

`__init__.py` verifies the JSON resources, exposes lexical and semantic
indexes and resolves models by frame name. `_validation.py` implements
constraints and serialization for the generated classes in `models.py`.
Regenerate the inventory with the repository's `extract.py`, followed by
`generate.py` for the bindings and checksums.

Derived from Berkeley FrameNet 1.7 at ICSI. Original material retains CC BY
3.0 and adaptations are CC BY 4.0. See ATTRIBUTION.md in the distribution.
