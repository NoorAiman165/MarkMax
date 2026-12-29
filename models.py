from pydantic import BaseModel, Field


class Assignment(BaseModel):
    name: str
    course: str = "General"
    deadline: str
    weight: float = Field(gt=0)
    task_type: str = "Other"
    estimated_hours: float = Field(gt=0)
    realistic_hours: float | None = None
    ratio: float | None = None
    priority_score: float | None = None


class PlanItem(BaseModel):
    assignment_name: str
    date: str
    hours: float = Field(gt=0)


class CriticResult(BaseModel):
    approved: bool
    reasons: list[str] = []
