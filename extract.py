"""Compile the Berkeley FrameNet 1.7 lexical inventory into JSON Schema 2020-12."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from html import unescape
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SOURCE_SHA256 = "22f6aad6fb799ba4dbed0440714e1118442ad7d7345351de37428581284f471c"
PACKAGE = Path(__file__).parent / "src" / "framenet_schemas"
SCHEMAS = PACKAGE / "schemas-1.7.json"
SEMANTICS = PACKAGE / "semantic-types-1.7.json"
NS = "{http://framenet.icsi.berkeley.edu}"


def _description(element):
    definition = element.findtext(NS + "definition", "")
    # Definition XML is itself escaped inside a text node. Retain the prose
    # and remove inline markup and marked examples from the derived data.
    prose = re.sub(r"<ex\b[^>]*>.*?</ex>", " ", definition, flags=re.DOTALL)
    return " ".join(unescape(re.sub(r"<[^>]*>", "", prose)).split())


def _names(element, tag):
    return [child.attrib["name"] for child in element.findall(NS + tag)]


def _property(fe):
    core = fe.attrib["coreType"]
    return {
        "type": "array",
        "minItems": 1,
        "items": {"type": "string", "minLength": 1},
        "description": _description(fe),
        "x-role-id": int(fe.attrib["ID"]),
        "x-core": core in {"Core", "Core-Unexpressed"},
        "x-core-type": core,
        "x-sem-types": _names(fe, "semType"),
        "x-requires": _names(fe, "requiresFE"),
        "x-excludes": _names(fe, "excludesFE"),
    }


def _lexical_sense(lu):
    parts = sorted(
        lu.findall(NS + "lexeme"), key=lambda item: int(item.attrib["order"])
    )
    return {
        "id": int(lu.attrib["ID"]),
        "name": lu.attrib["name"],
        "pos": lu.attrib["POS"],
        "sem_types": _names(lu, "semType"),
        "lexemes": [
            {
                "name": item.attrib["name"],
                "pos": item.attrib["POS"],
                "break_before": item.get("breakBefore") == "true",
                "headword": item.get("headword") == "true",
            }
            for item in parts
        ],
    }


def _schema(frame, indexed, relations):
    name = frame.attrib["name"]
    roles = {fe.attrib["name"]: _property(fe) for fe in frame.findall(NS + "FE")}
    groups = [_names(group, "memberFE") for group in frame.findall(NS + "FEcoreSet")]
    senses = []
    for lu in frame.findall(NS + "lexUnit"):
        # Fidelity to luIndex matters. The frame XML includes additional
        # problem entries that are not in the released lexical inventory.
        key = int(lu.attrib["ID"])
        if key in indexed:
            if indexed.pop(key) != (name, lu.attrib["name"]):
                raise ValueError(f"mismatched lexical unit {key}")
            senses.append(_lexical_sense(lu))
        elif lu.get("status") != "Problem":
            raise ValueError(f"unexpected unindexed lexical unit {key}")
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"urn:framenet:1.7:{name}",
        "title": name,
        "description": _description(frame),
        "type": "object",
        "additionalProperties": False,
        "properties": roles,
        "x-frame-id": int(frame.attrib["ID"]),
        "x-sem-types": _names(frame, "semType"),
        "x-core-sets": groups,
        "x-lexical-units": senses,
        "x-relations": relations,
    }
    needs = {role: d["x-requires"] for role, d in roles.items() if d["x-requires"]}
    if needs:
        schema["dependentRequired"] = needs
    exclusions = {
        tuple(sorted((role, other)))
        for role, definition in roles.items()
        for other in definition["x-excludes"]
    }
    rules = [{"anyOf": [{"required": [role]} for role in group]} for group in groups]
    rules += [{"not": {"required": list(pair)}} for pair in sorted(exclusions)]
    if rules:
        schema["allOf"] = rules
    return schema


def extract(archive: Path) -> tuple[dict, dict]:
    """Build frame schemas and the semantic type hierarchy from a verified local ZIP."""
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SOURCE_SHA256:
            raise ValueError("unexpected FrameNet release SHA-256")
        stream.seek(0)
        with ZipFile(stream) as data:

            def read(name):
                return ET.fromstring(data.read("framenet_v17/" + name))

            senses = {
                int(row.attrib["ID"]): (row.attrib["frameName"], row.attrib["name"])
                for row in read("luIndex.xml").findall(NS + "lu")
            }
            relations = defaultdict(list)
            for family in read("frRelation.xml"):
                for link in family:
                    child = link.attrib["subFrameName"]
                    relations[child].append(
                        {
                            "kind": family.attrib["name"],
                            "child": child,
                            "parent": link.attrib["superFrameName"],
                            "role_pairs": [
                                [pair.attrib["subFEName"], pair.attrib["superFEName"]]
                                for pair in link
                            ],
                        }
                    )
            types = {
                entry.attrib["name"]: [
                    p.attrib["superTypeName"] for p in entry.findall(NS + "superType")
                ]
                for entry in read("semTypes.xml")
            }
            frames = {}
            for path in sorted(data.namelist()):
                if path.startswith("framenet_v17/frame/") and path.endswith(".xml"):
                    element = ET.fromstring(data.read(path))
                    name = element.attrib["name"]
                    frames[name] = _schema(element, senses, relations[name])
    if senses or len(frames) != 1221:
        raise ValueError("incomplete frame or lexical inventory")
    return frames, types


def _rows(dictionary):
    # One row per named resource keeps updates local and XML role order intact.
    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    rows = (f"  {encode(k)}: {encode(v)}" for k, v in sorted(dictionary.items()))
    return ("{\n" + ",\n".join(rows) + "\n}\n").encode()


def main() -> None:
    """Write derived JSON files or compare both artifacts with a fresh extraction."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    frames, types = extract(args.archive)
    for target, payload in ((SCHEMAS, frames), (SEMANTICS, types)):
        data = _rows(payload)
        if args.check:
            if data != target.read_bytes():
                raise SystemExit(f"stale resource: {target.name}")
        else:
            target.write_bytes(data)


if __name__ == "__main__":
    main()
