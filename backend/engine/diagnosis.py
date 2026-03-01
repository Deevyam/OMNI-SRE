"""
Omni-SRE — Cognitive Diagnosis Engine
Wraps Mistral Large 3 for log analysis, severity grading, and remediation planning.
"""
import json
from mistralai import Mistral
from backend.models.schemas import DiagnosisResult, RemediationPlan, SeverityLevel, RemediationStep
from backend.engine.prompts import (
    SYSTEM_PROMPT_DIAGNOSIS,
    SYSTEM_PROMPT_REMEDIATION,
    SYSTEM_PROMPT_SEVERITY_JUDGE,
)


PLACEHOLDER_KEYS = {"", "your_mistral_api_key_here"}


class DiagnosisEngine:
    def __init__(self, api_key: str, model: str = "mistral-large-latest"):
        self.model = model
        self.last_token_usage = {}
        if api_key and api_key.strip().lower() not in PLACEHOLDER_KEYS:
            self.client = Mistral(api_key=api_key)
            print("✅ Diagnosis Engine initialized (Mistral Large)")
        else:
            self.client = None
            print("⚠️ No valid Mistral API key — Diagnosis Engine in offline mode")

    async def analyze_logs(
        self, logs: str, context: str = "", service_name: str = ""
    ) -> DiagnosisResult:
        """
        Send logs + memory-augmented context to Mistral Large 3 for root cause analysis.
        """
        if not self.client:
            return DiagnosisResult(
                root_cause="⚠️ Mistral API key not configured. Add your key to .env to enable AI diagnosis.",
                affected_services=[service_name] if service_name else [],
                evidence=["Configure MISTRAL_API_KEY in .env to activate the cognitive diagnosis engine"],
                severity=SeverityLevel.P3,
                confidence=0.0,
                summary="Diagnosis engine offline — please configure API key",
            )

        user_prompt = f"""## INCOMING INCIDENT

### Service: {service_name or "Unknown"}

### Logs / Stack Trace:
```
{logs}
```

### Historical Memory Context:
{context if context else "No prior incidents found in memory."}

Analyze these logs and provide your diagnosis in the required JSON format.
"""
        try:
            response = await self.client.chat.complete_async(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_DIAGNOSIS},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.1,  # Low temp for precise analysis
            )

            self.last_token_usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

            result_json = json.loads(response.choices[0].message.content)

            return DiagnosisResult(
                root_cause=result_json.get("root_cause", "Unable to determine"),
                affected_services=result_json.get("affected_services", []),
                evidence=result_json.get("evidence", []),
                severity=SeverityLevel(result_json.get("severity", "P2")),
                confidence=float(result_json.get("confidence", 0.5)),
                summary=result_json.get("summary", ""),
            )

        except Exception as e:
            return DiagnosisResult(
                root_cause=f"Diagnosis engine error: {str(e)}",
                severity=SeverityLevel.P2,
                confidence=0.0,
                summary=f"Error during analysis: {str(e)}",
            )

    async def grade_severity(self, diagnosis: DiagnosisResult) -> dict:
        """
        LLM-as-a-Judge: independently evaluate incident severity.
        """
        user_prompt = f"""## INCIDENT DIAGNOSIS TO EVALUATE:

Root Cause: {diagnosis.root_cause}
Affected Services: {', '.join(diagnosis.affected_services)}
Evidence: {json.dumps(diagnosis.evidence)}
Initial Severity: {diagnosis.severity}
Summary: {diagnosis.summary}

Evaluate the severity of this incident using the required dimensions.
"""
        try:
            response = await self.client.chat.complete_async(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_SEVERITY_JUDGE},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            return {"error": str(e), "overall_severity": diagnosis.severity}

    async def propose_remediation(self, diagnosis: DiagnosisResult) -> RemediationPlan:
        """
        Generate a remediation plan with HITL gates for destructive actions.
        """
        if not self.client:
            return RemediationPlan(
                steps=[RemediationStep(
                    description="Configure MISTRAL_API_KEY in .env to enable AI-generated remediation plans",
                    is_destructive=False,
                    requires_approval=False,
                )],
                rollback_plan="N/A — engine offline",
            )

        user_prompt = f"""## INCIDENT REQUIRING REMEDIATION:

Root Cause: {diagnosis.root_cause}
Severity: {diagnosis.severity}
Affected Services: {', '.join(diagnosis.affected_services)}
Evidence: {json.dumps(diagnosis.evidence)}
Summary: {diagnosis.summary}

Propose a remediation plan in the required JSON format.
Ensure destructive commands are flagged and require human approval.
"""
        try:
            response = await self.client.chat.complete_async(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_REMEDIATION},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            )

            result_json = json.loads(response.choices[0].message.content)

            steps = []
            for step_data in result_json.get("steps", []):
                steps.append(RemediationStep(
                    description=step_data.get("description", ""),
                    command=step_data.get("command"),
                    is_destructive=step_data.get("is_destructive", False),
                    requires_approval=step_data.get("requires_approval", False),
                ))

            return RemediationPlan(
                steps=steps,
                estimated_time_minutes=result_json.get("estimated_time_minutes", 5),
                rollback_plan=result_json.get("rollback_plan", "No rollback plan provided"),
            )

        except Exception as e:
            return RemediationPlan(
                steps=[RemediationStep(
                    description=f"Error generating plan: {str(e)}",
                    is_destructive=False,
                    requires_approval=False,
                )],
                rollback_plan="Manual investigation required",
            )
