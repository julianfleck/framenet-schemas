"""Validation and serialization shared by the generated Pydantic classes."""

from typing import Annotated, ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from . import get_schema

Fillers = Annotated[list[Annotated[str, Field(min_length=1)]], Field(min_length=1)]


def slot(name: str):
    """Allow omission but reject explicitly empty lists or null values."""
    return Field(default_factory=list, alias=name)


class Frame(BaseModel):
    """A closed role-to-fillers object with FrameNet co-occurrence constraints."""

    model_config = ConfigDict(
        extra="forbid", strict=True, serialize_by_alias=True, defer_build=True
    )
    frame_name: ClassVar[str]

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema, handler):
        return get_schema(cls.frame_name)

    @model_validator(mode="after")
    def check_roles(self) -> Self:
        """Check each satisfied CoreSet, implication and excluded pair."""
        schema = get_schema(self.frame_name)
        fields = type(self).model_fields
        names = {fields[key].alias for key in self.model_fields_set}
        for role, others in schema.get("dependentRequired", {}).items():
            if role in names and not names.issuperset(others):
                raise ValueError(f"{role} requires {others}")
        for rule in schema.get("allOf", []):
            if "anyOf" in rule:
                group = [item["required"][0] for item in rule["anyOf"]]
                if names.isdisjoint(group):
                    raise ValueError(f"expected a member of {group}")
            elif names.issuperset(rule["not"]["required"]):
                raise ValueError(f"incompatible roles {rule['not']['required']}")
        return self

    @model_serializer(mode="wrap")
    def serialize_roles(self, handler):
        """Keep omitted properties absent in JSON, including across nested models."""
        return {key: value for key, value in handler(self).items() if value}
