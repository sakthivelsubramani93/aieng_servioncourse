from pydantic import BaseModel, ConfigDict, Field

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Needs(Strict):
    channels: list[str] = Field(min_length=1)
    summary: str

class Component(Strict):
    name: str
    detail: str
    sources: list[str] = Field(min_length=1)

class Recommendation(Strict):
    components: list[Component] = Field(min_length=1)
    risks: list[str]
    tests: list[str]
