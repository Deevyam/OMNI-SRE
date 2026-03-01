"""
Omni-SRE — Synthetic Monitor Generator
Auto-generates Playwright monitoring scripts after incident resolution.
Implements the "Monitoring as Code" philosophy.
"""
import json
from mistralai import Mistral
from backend.engine.prompts import SYSTEM_PROMPT_MONITOR_GENERATOR
from backend.models.schemas import Incident


class MonitorGenerator:
    def __init__(self, api_key: str):
        self.client = Mistral(api_key=api_key)

    async def generate_monitor(self, incident: Incident) -> dict:
        """
        Given a resolved incident, generate a Playwright synthetic monitoring script
        that will detect recurrence of the same issue.
        """
        prompt = f"""## RESOLVED INCIDENT:

Title: {incident.title}
Root Cause: {incident.diagnosis.root_cause if incident.diagnosis else 'Unknown'}
Affected Services: {', '.join(incident.diagnosis.affected_services) if incident.diagnosis else 'Unknown'}
Severity: {incident.diagnosis.severity if incident.diagnosis else 'P3'}
Resolution: {incident.resolution_notes or 'Fixed via automated remediation'}

Generate a Playwright monitoring script that will detect if this issue recurs.
The script should check the specific conditions that caused this failure.
"""
        try:
            response = await self.client.chat.complete_async(
                model="mistral-large-latest",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_MONITOR_GENERATOR},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
            )

            script_content = response.choices[0].message.content

            # Clean up markdown code fences if present
            if script_content.startswith("```"):
                lines = script_content.split("\n")
                script_content = "\n".join(lines[1:-1])

            return {
                "success": True,
                "script": script_content,
                "filename": f"monitor_{incident.id}.spec.js",
                "incident_id": incident.id,
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "script": "",
                "incident_id": incident.id,
            }
