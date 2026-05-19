from typing import Literal

from pydantic import BaseModel, ConfigDict


class CategoryFieldDef(BaseModel):
    """One attribute-field definition rendered by the AI wizard's dynamic form."""

    key: str
    label: str
    # "string" → text input; "int" → number input; "select" → dropdown (with options).
    type: Literal["string", "int", "select", "textarea"]
    options: list[str] = []
    placeholder: str | None = None


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_profile_id: int
    name: str
    schema_definition: dict
    guidance_text: str | None
