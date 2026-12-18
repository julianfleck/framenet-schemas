"""Exercise the distribution's complete lexical inventory without an XML download."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

import framenet_schemas as fn

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "framenet_schemas"


def test_release_facts_and_references():
    """Cover the published inventory size, XML identities and constraints."""
    frames = fn.catalog()
    assert len(frames) == 1221
    assert len({s["x-frame-id"] for s in frames.values()}) == len(frames)
    assert sum(bool(s["x-core-sets"]) for s in frames.values()) == 319
    assert sum(len(s["properties"]) for s in frames.values()) == 11428
    assert sum(len(s["x-lexical-units"]) for s in frames.values()) == 13572
    assert sum(len(s["x-relations"]) for s in frames.values()) == 2070
    assert fn.lu_to_frames()["buy.v"] == ("Commerce_buy",)
    buy = frames["Commerce_buy"]
    assert [k for k, v in buy["properties"].items() if v["x-core"]] == [
        "Buyer",
        "Goods",
    ]
    assert "commercial transaction" in buy["description"]
    assert "Goods" in buy["properties"]["Buyer"]["description"]
    assert ("Perspective_on", "Commerce_goods-transfer") in {
        (r["kind"], r["parent"]) for r in buy["x-relations"]
    }
    assert (
        frames["Activity"]["properties"]["Activity"]["x-core-type"]
        == "Core-Unexpressed"
    )
    assert frames["Abounding_with"]["properties"]["Theme"]["x-sem-types"] == [
        "Physical_object"
    ]
    parents = fn.sem_parents()
    assert parents["Sentient"] == ("Animate_being",)
    for name, schema in frames.items():
        roles = schema["properties"]
        assert all(set(group) <= roles.keys() for group in schema["x-core-sets"])
        for role in roles.values():
            assert set(role["x-sem-types"]) <= parents.keys()
            assert set(role["x-requires"] + role["x-excludes"]) <= roles.keys()
        for link in schema["x-relations"]:
            assert link["child"] == name
            parent = frames[link["parent"]]
            for local_role, parent_role in link["role_pairs"]:
                assert local_role in roles and parent_role in parent["properties"]


def test_integrity_and_generation(tmp_path):
    """Check all distributed digests and generation without fetching source data."""
    assert (
        fn.CATALOG_SHA256
        == "6287864381332f0ecb2c8e136fce37ba19bd3133fa5346b80059442f89e8b282"
    )
    for filename, digest in fn.manifest()["checksums"].items():
        path = (ROOT if filename == "index.d.ts" else PACKAGE) / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    subprocess.run([sys.executable, "generate.py", "--check"], cwd=ROOT, check=True)
    fake = tmp_path / "fake.zip"
    fake.write_bytes(b"not the release")
    invalid = subprocess.run(
        [sys.executable, "extract.py", "--check", str(fake)],
        check=False,
        cwd=ROOT,
        capture_output=True,
    )
    assert invalid.returncode and b"SHA-256" in invalid.stderr


def test_pydantic_and_json_schema_roundtrip_all_frames():
    """Run the exact same synthetic examples as the TypeScript compiler and Node."""
    examples = json.loads((ROOT / "tests" / "examples.json").read_bytes())
    schemas = fn.catalog()
    assert examples.keys() == schemas.keys()
    for name, schema in schemas.items():
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(examples[name])
        cls = fn.model_for(name)
        assert cls.model_json_schema() == schema
        obj = cls.model_validate_json(json.dumps(examples[name]))
        assert json.loads(obj.model_dump_json()) == examples[name]
        assert cls.model_validate(obj.model_dump()) == obj


@pytest.mark.parametrize(
    ("name", "payload"),
    [
        ("Commerce_buy", {"Unlisted": ["x"]}),
        ("Commerce_buy", {"Goods": []}),
        ("Commerce_buy", {"Buyer": [""]}),
        ("Commerce_buy", {"Buyer": [12]}),
        ("Commerce_buy", {"Buyer": None}),
        ("Adducing", {}),
        ("Amalgamation", {"Part_1": ["x"]}),
        ("Amalgamation", {"Part_1": ["x"], "Part_2": ["y"], "Parts": ["x and y"]}),
    ],
)
def test_invalid_roles(name, payload):
    """Reject the same malformed assignments in Pydantic and JSON Schema."""
    assert not Draft202012Validator(fn.get_schema(name)).is_valid(payload)
    with pytest.raises(ValidationError):
        fn.model_for(name).model_validate(payload)


def test_names_and_copy_isolation():
    """Keep punctuation and repeated values intact in the public JSON shape."""
    change = fn.get_schema("Commerce_buy")
    change["properties"].clear()
    assert "Buyer" in fn.get_schema("Commerce_buy")["properties"]
    payload = {"Co-participant": ["Lee", "Lee"]}
    assert fn.model_for("Hunting").model_validate(payload).model_dump() == payload
    with pytest.raises(KeyError):
        fn.get_schema("Commerce_goods_transfer")
    assert fn.model_for("Commerce_goods-transfer").__name__ == "Commerce_goods_transfer"
