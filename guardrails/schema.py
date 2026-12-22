"""Strict Pydantic contracts for everything the model produces."""
import json
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

ReadTool = Literal["search_documents", "get_checklist", "knowledge_lookup"]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

class AgentConfig(Strict):
    agent_name: str = Field(pattern=r"^[a-z][a-z0-9_\-]{2,30}$")
    permission: Literal["read_only"]
    tools: list[ReadTool] = Field(min_length=1, max_length=3)
    max_tool_calls: int = Field(ge=1, le=5)

    @field_validator("tools")
    @classmethod
    def unique(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("duplicate tools")
        return v

class ToolRequest(Strict):
    tool: str = Field(max_length=50)
    args: dict[str, str]

class QueryArgs(Strict):
    query: str = Field(min_length=1, max_length=200)

class ChecklistArgs(Strict):
    name: str = Field(pattern=r"^[a-z_]{1,30}$")

if __name__ == "__main__":
    with open("schemas/agent_config.schema.json", "w") as f:
        json.dump(AgentConfig.model_json_schema(), f, indent=2)
