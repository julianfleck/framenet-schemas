#!/bin/sh
# Exercise the release archives from an empty consumer directory.
set -eu
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
uv build --out-dir "$work"
npm pack --pack-destination "$work"
cd "$work"
tar -tzf ./*.tar.gz
tar -tzf ./*.tgz
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python ./*.whl
.venv/bin/python -I - <<'PY'
from framenet_schemas import catalog, lu_to_frames, model_for, sem_parents
from importlib.metadata import distribution

files = distribution("framenet-schemas").files
assert {"ATTRIBUTION.md", "LICENSE"} <= {f.name for f in files}
assert all(f.suffix in {"", ".py", ".pyc", ".md", ".json"} for f in files)
assert len(catalog()) == 1221 and len(sem_parents()) == 109
(name,) = lu_to_frames()["buy.v"]
payload = {"Buyer": ["Mia"], "Goods": ["tea", "rice"]}
assert model_for(name).model_validate(payload).model_dump() == payload
PY
npm install --ignore-scripts --no-audit --no-fund ./*.tgz typescript@5.9.3
cat > check.ts <<'TS'
import { schemas, semanticTypes, manifest, type Commerce_buy } from "framenet-schemas";
const purchase: Commerce_buy = { Buyer: ["Mia"], Goods: ["tea", "rice"] };
if (Object.keys(schemas).length !== 1221 || manifest.release !== "1.7" ||
    Object.keys(semanticTypes).length !== 109 || !schemas.Commerce_buy.properties.Buyer ||
    JSON.parse(JSON.stringify(purchase)).Goods.length !== 2) throw Error("bad package");
TS
node_modules/.bin/tsc --strict --exactOptionalPropertyTypes --module node16 check.ts
node check.js
node -e 'for (const name of ["schemas", "manifest", "semantic-types"]) require("framenet-schemas/" + name + ".json")'
