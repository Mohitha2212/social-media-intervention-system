"""Pydantic model that validates the six inputs sent to POST /predict."""
from pydantic import BaseModel, ConfigDict, Field

from backend.limits import LIMITS as L


class UsageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_usage_minutes: float = Field(..., ge=L["total_usage_minutes"]["min"], le=L["total_usage_minutes"]["max"], allow_inf_nan=False)
    sessions: int = Field(..., ge=L["sessions"]["min"], le=L["sessions"]["max"])
    avg_session_minutes: float = Field(..., ge=L["avg_session_minutes"]["min"], le=L["avg_session_minutes"]["max"], allow_inf_nan=False)
    late_night_minutes: float = Field(..., ge=L["late_night_minutes"]["min"], le=L["late_night_minutes"]["max"], allow_inf_nan=False)
    study_time_minutes: float = Field(..., ge=L["study_time_minutes"]["min"], le=L["study_time_minutes"]["max"], allow_inf_nan=False)
    usage_spikes: int = Field(..., ge=L["usage_spikes"]["min"], le=L["usage_spikes"]["max"])
