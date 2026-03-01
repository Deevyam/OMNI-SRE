"""
Omni-SRE Pydantic Models — shared data schemas
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class SeverityLevel(str, Enum):
    P0 = "P0"  # Critical — full outage
    P1 = "P1"  # High — major feature down
    P2 = "P2"  # Medium — degraded performance
    P3 = "P3"  # Low — minor issue
    P4 = "P4"  # Info — cosmetic / non-urgent


class DiagnosisResult(BaseModel):
    root_cause: str = Field(..., description="Root cause of the incident")
    affected_services: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list, description="Specific log lines cited")
    severity: SeverityLevel = SeverityLevel.P2
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    summary: str = ""


class RemediationStep(BaseModel):
    description: str
    command: Optional[str] = None
    is_destructive: bool = False
    requires_approval: bool = False


class RemediationPlan(BaseModel):
    diagnosis_id: str = ""
    steps: list[RemediationStep] = Field(default_factory=list)
    estimated_time_minutes: int = 5
    rollback_plan: str = ""


class Incident(BaseModel):
    id: str = ""
    title: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    logs: str = ""
    diagnosis: Optional[DiagnosisResult] = None
    remediation: Optional[RemediationPlan] = None
    resolved: bool = False
    resolution_notes: str = ""


class MemoryEntry(BaseModel):
    id: str = ""
    incident_summary: str = ""
    root_cause: str = ""
    resolution: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    similarity_score: float = 0.0


# === API Request/Response models ===

class AnalyzeRequest(BaseModel):
    logs: str = Field(..., description="Raw logs or stack trace to analyze")
    service_name: str = ""
    additional_context: str = ""


class AnalyzeResponse(BaseModel):
    incident_id: str
    diagnosis: DiagnosisResult
    remediation: RemediationPlan
    memory_matches: list[MemoryEntry] = Field(default_factory=list)
    token_usage: dict = Field(default_factory=dict)


class ExecuteRequest(BaseModel):
    command: str
    incident_id: str = ""
    approved: bool = False


class ExecuteResponse(BaseModel):
    success: bool
    output: str = ""
    requires_approval: bool = False
    command: str = ""


class VoiceCommandRequest(BaseModel):
    audio_base64: Optional[str] = None
    text: Optional[str] = None  # Fallback text input


class AgentMessage(BaseModel):
    """WebSocket message format"""
    type: str  # "diagnosis", "voice", "execution", "memory", "status", "approval_request", "conversation"
    data: dict = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# === Conversation models ===

class ConversationMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ConversationRequest(BaseModel):
    text: str
    incident_id: Optional[str] = None


class ConversationResponse(BaseModel):
    response_text: str
    action: Optional[str] = None
    suggested_commands: list[str] = Field(default_factory=list)
    token_usage: dict = Field(default_factory=dict)


# === Token tracking models ===

class TokenUsageStats(BaseModel):
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    estimated_tokens_without_memory: int = 0
    tokens_saved: int = 0
    savings_percentage: float = 0.0
    estimated_cost_usd: float = 0.0
    estimated_savings_usd: float = 0.0
    analysis_count: int = 0
