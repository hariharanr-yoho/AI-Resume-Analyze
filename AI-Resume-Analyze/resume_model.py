from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
class SkillData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill: str = Field(min_length=1)
    evidence: Optional[str] = None
class ResumeData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidate_name: Optional[str] = None
    skills: list[SkillData] = Field(min_length=1)
    years_of_experience: Optional[float] = Field(
        default=None,
        ge=0,
        le=50
    )
    education: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
