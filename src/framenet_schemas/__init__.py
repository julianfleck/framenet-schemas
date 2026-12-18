"""Read the pinned FrameNet 1.7 JSON Schemas and generated Python models."""

import hashlib
import json
from collections import defaultdict
from copy import deepcopy
from functools import cache
from importlib.resources import files
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import BaseModel

_DATA = files(__name__)
_MANIFEST = json.loads(_DATA.joinpath("manifest.json").read_bytes())
ARCHIVE_SHA256 = _MANIFEST["archive_sha256"]
CATALOG_SHA256 = _MANIFEST["checksums"]["schemas-1.7.json"]


def manifest() -> dict:
    """Return a fresh copy of the version, license and resource checksums."""
    return deepcopy(_MANIFEST)


@cache
def _read(filename: str) -> dict:
    raw = _DATA.joinpath(filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != _MANIFEST["checksums"][filename]:
        raise ValueError(f"{filename} failed SHA-256 verification")
    return json.loads(raw)


def get_schema(name: str) -> dict:
    """Return a copy of one frame's JSON Schema. Unknown frame names raise KeyError."""
    return deepcopy(_read("schemas-1.7.json")[name])


def catalog() -> dict[str, dict]:
    """Return the complete inventory, keyed by FrameNet name in original spelling."""
    return deepcopy(_read("schemas-1.7.json"))


def sem_parents() -> dict[str, tuple[str, ...]]:
    """Return direct semantic type parents, including an empty tuple for roots."""
    return {
        name: tuple(parents)
        for name, parents in _read("semantic-types-1.7.json").items()
    }


def lu_to_frames() -> dict[str, tuple[str, ...]]:
    """Map exact lexical-unit names, including POS, to all evoked frame names."""
    names = defaultdict(set)
    for frame, schema in _read("schemas-1.7.json").items():
        for sense in schema["x-lexical-units"]:
            names[sense["name"]].add(frame)
    return {name: tuple(sorted(matches)) for name, matches in names.items()}


def model_for(name: str) -> "type[BaseModel]":
    """Resolve the generated Pydantic class using the original frame name."""
    from .models import MODELS

    return MODELS[name]
