# framenet-schemas

Unofficial. Not affiliated with or endorsed by the FrameNet project at ICSI Berkeley.

Look up the roles of a Berkeley FrameNet 1.7 frame and validate assignments
with JSON Schema 2020-12 or Pydantic. TypeScript users get a generated type
for each frame. All three use the same role names and JSON representation.

The inventory covers 1,221 frames, 11,428 roles, 13,572 indexed lexical units
and 2,070 frame relations. The packages include the derived schemas and
semantic type hierarchy. Lookup and validation run offline.

## Python

From this checkout, install with `python -m pip install .` in a Python 3.12+
environment.

```python
from framenet_schemas import get_schema, lu_to_frames, model_for

(name,) = lu_to_frames()["buy.v"]
assert name == "Commerce_buy"
roles = get_schema(name)["properties"]
assert [key for key, role in roles.items() if role["x-core"]] == ["Buyer", "Goods"]

purchase = model_for(name).model_validate({"Buyer": ["Mia"], "Goods": ["tea", "rice"]})
print(purchase.model_dump_json())
```

You can also import `Commerce_buy` directly from `framenet_schemas.models`.
Generated identifiers replace hyphens with underscores. Use the original
FrameNet spelling in lookups and JSON, e.g. `model_for("Commerce_goods-transfer")`.
Unknown frame names raise `KeyError`. The loader checks each JSON resource
against the bundled manifest on first access.

## JavaScript and TypeScript

Run `npm pack` in this checkout, then `npm install /path/to/framenet-schemas-0.1.0.tgz`
in your project. Enable TypeScript's `strict` and `exactOptionalPropertyTypes`.

```ts
import { schemas, type Commerce_buy } from "framenet-schemas";

const purchase: Commerce_buy = { Buyer: ["Mia"], Goods: ["tea", "rice"] };
console.log(schemas.Commerce_buy.description, JSON.stringify(purchase));
```

Use `FrameTypes["Commerce_goods-transfer"]` for names containing punctuation.
The package exports `schemas`, `semanticTypes` and `manifest` as JavaScript
objects. CommonJS can also load the JSON directly with
`require("framenet-schemas/schemas.json")`, and likewise for
`semantic-types.json` and `manifest.json`. Validate untrusted data against
the individual frame schema at runtime. TypeScript alone cannot enforce
string length or reject every extra property on existing objects.

## Reading a schema

Each role maps to a nonempty array of nonempty strings. Arrays preserve
order and repeated fillers. Omit a role when it has no value. Unknown
properties and explicit nulls fail validation.

* `x-core-type` preserves the FrameNet classification. `x-core` marks
  Core and Core-Unexpressed roles. A core label alone does not require
  an overt filler. A CoreSet requires at least one member in this representation.
  The 319 frames with CoreSets declare them in `x-core-sets`.
* `x-requires` and `x-excludes` record co-occurrence constraints. The schema
  enforces them through `dependentRequired` and `allOf` rules.
* `x-sem-types` lists semantic types. Python's `sem_parents()` and JavaScript's
  `semanticTypes` map each type to its direct parents. Checking whether
  a string actually names an entity of that type requires separate evidence.
* `x-lexical-units` includes senses listed in the release's `luIndex.xml`.
  Python's `lu_to_frames()` matches exact names including part of speech.
  `x-relations` lists links from this frame to the XML super-frame, with
  role pairs in child, parent order. For example, `Commerce_buy` has a
  `Perspective_on` link to `Commerce_goods-transfer`.
* Descriptions retain definition prose after removing markup and marked
  examples. Fifteen roles have empty descriptions. The source supplies
  no text for twelve and only examples for three.

## Reproduce the inventory

Install the test tools and verify the checked-in files from the repository root.

```sh
python -m pip install '.[test]'
python generate.py --check
python -m pytest
npm ci
npm test
```

Both language suites round-trip the same 1,221 synthetic examples. The
manifest records the source archive SHA-256 and checksums for both JSON
resources and both generated bindings. Python exposes these through
`manifest()`, `ARCHIVE_SHA256` and `CATALOG_SHA256`.

To verify extraction separately, obtain the
[NLTK FrameNet 1.7 archive](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/framenet_v17.zip)
and run `python extract.py --check /path/to/framenet_v17.zip`. The extractor
checks SHA-256 `22f6aad6fb799ba4dbed0440714e1118442ad7d7345351de37428581284f471c`
before reading the XML. To rebuild, run `extract.py` and then `generate.py`
without `--check`. The archive stays outside the distributions.

## Credits and licenses

[Berkeley FrameNet](http://framenet.icsi.berkeley.edu), International Computer
Science Institute, Release 1.7. See Fillmore and Baker, *A Frames Approach to
Semantic Analysis*. The original data retain CC BY 3.0 as identified by NLTK.
The schema adaptations are CC BY 4.0. See [attribution and reuse details](ATTRIBUTION.md).
Original software is [MIT licensed](LICENSE).
