from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


ConstraintType = Literal[
    "scheduled_workload",
    "deployment_freeze",
    "security_audit",
    "critical_workload",
    "previous_outage",
    "compliance_hold",
    "custom",
]

ValidityType = Literal["recurring", "temporary", "permanent"]
ScopeType = Literal["resource", "team", "global"]
DecisionType = Literal["accept", "reject", "postpone", "clarify_yes", "clarify_no"]
OutcomeType = Literal[
    "successful_downsize",
    "savings_achieved",
    "latency_alert",
    "rollback",
    "failed_deployment",
]
MemoryType = Literal["fact", "experience", "belief"]


class ExtractedConstraint(BaseModel):
    constraint_type: ConstraintType = "custom"
    resource: str = Field(..., min_length=1)
    team: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=3, max_length=500)
    validity: ValidityType = "recurring"
    scope: ScopeType = "resource"
    expires_at: Optional[str] = None
    confidence: float = Field(default=0.80, ge=0.0, le=1.0)
    workload_pattern: Optional[str] = None

    @field_validator("expires_at")
    @classmethod
    def validate_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if len(v) == 10 and v[4] == "-" and v[7] == "-":
            return v
        return None


class DecisionRequest(BaseModel):
    decision: Literal["accept", "reject", "postpone"]
    explanation: str = Field(default="", max_length=1000)
    expires_at_override: Optional[str] = None


class ClarificationRequest(BaseModel):
    applies: bool
    explanation: str = Field(default="", max_length=1000)


class OutcomeRequest(BaseModel):
    outcome_type: OutcomeType
    monthly_savings_actual: float = Field(default=0.0, ge=0.0)
    latency_delta_ms: float = Field(default=0.0)
    notes: str = Field(..., min_length=2, max_length=1000)


class ConstraintCreateRequest(BaseModel):
    constraint_type: ConstraintType = "deployment_freeze"
    scope: ScopeType = "team"
    resource_name: Optional[str] = None
    team: Optional[str] = None
    workload_pattern: Optional[str] = None
    reason: str = Field(..., min_length=3, max_length=500)
    validity: ValidityType = "temporary"
    expires_at: Optional[str] = None
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)


class MemoryQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    memory_types: Optional[list[MemoryType]] = None
    limit: int = Field(default=8, ge=1, le=25)


class ReflectRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)


class ReevaluateRequest(BaseModel):
    evaluation_date: Optional[str] = None


class ApiStatusResponse(BaseModel):
    status: str
    llm_mode: str
    llm_model: str
    memory_mode: str
    hindsight_bank_id: str
    simulated_data: bool = True
    details: dict[str, Any] = {}
