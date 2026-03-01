"""
Omni-SRE — Long-Term Contextual Memory Manager
Uses Mem0 to store and retrieve incident history, reducing token costs and diagnosis latency.
"""
from mem0 import Memory
from backend.models.schemas import Incident, MemoryEntry
from datetime import datetime


class MemoryManager:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.memory = None
        self._fallback_store = []  # Always available
        self._initialize()

    def _is_real_key(self, key: str) -> bool:
        """Check if an API key is real (not a placeholder)"""
        placeholders = {"", "your_mem0_api_key_here", "your_mistral_api_key_here"}
        return bool(key) and key.strip().lower() not in placeholders

    def _initialize(self):
        """Initialize Mem0 with config — falls back to in-memory store gracefully"""
        try:
            if self._is_real_key(self.api_key):
                config = {
                    "llm": {
                        "provider": "mistral",
                        "config": {
                            "model": "mistral-large-latest",
                            "api_key": self.api_key,
                        }
                    },
                    "version": "v1.1"
                }
                self.memory = Memory.from_config(config)
                print("✅ Mem0 memory layer initialized (cloud)")
            else:
                print("⚠️ No valid Mem0 API key — using in-memory fallback store")
                self.memory = None
        except Exception as e:
            print(f"⚠️ Mem0 initialization failed, using fallback: {e}")
            self.memory = None

    async def store_incident(self, incident: Incident):
        """
        Store an incident in long-term memory for future retrieval.
        Encodes the diagnosis, resolution, and key identifiers.
        """
        memory_text = (
            f"Incident {incident.id}: {incident.title}. "
            f"Root cause: {incident.diagnosis.root_cause if incident.diagnosis else 'Unknown'}. "
            f"Severity: {incident.diagnosis.severity if incident.diagnosis else 'Unknown'}. "
            f"Affected services: {', '.join(incident.diagnosis.affected_services) if incident.diagnosis else 'Unknown'}. "
            f"Evidence: {'; '.join(incident.diagnosis.evidence[:3]) if incident.diagnosis else 'None'}. "
            f"Resolution: {incident.resolution_notes or 'Pending'}."
        )

        try:
            if self.memory:
                self.memory.add(
                    memory_text,
                    user_id="omni-sre-agent",
                    metadata={
                        "incident_id": incident.id,
                        "severity": incident.diagnosis.severity if incident.diagnosis else "P3",
                        "timestamp": incident.timestamp.isoformat(),
                    }
                )
                print(f"💾 Stored incident {incident.id} in memory")
            else:
                self._fallback_store.append({
                    "text": memory_text,
                    "incident_id": incident.id,
                    "timestamp": datetime.utcnow().isoformat(),
                })
        except Exception as e:
            print(f"⚠️ Failed to store incident in memory: {e}")

    async def search_similar(self, query: str, limit: int = 5) -> list[MemoryEntry]:
        """
        Search for similar past incidents using semantic similarity.
        This is queried BEFORE calling the LLM, massively reducing token costs.
        """
        try:
            if self.memory:
                results = self.memory.search(
                    query=query,
                    user_id="omni-sre-agent",
                    limit=limit,
                )
                entries = []
                for r in results.get("results", results) if isinstance(results, dict) else results:
                    memory_data = r if isinstance(r, dict) else {"memory": str(r)}
                    entries.append(MemoryEntry(
                        id=memory_data.get("id", ""),
                        incident_summary=memory_data.get("memory", ""),
                        root_cause=memory_data.get("memory", ""),
                        similarity_score=memory_data.get("score", 0.0),
                    ))
                return entries
            else:
                # Fallback: simple substring matching
                entries = []
                query_lower = query.lower()
                for item in self._fallback_store:
                    if any(word in item["text"].lower() for word in query_lower.split()[:5]):
                        entries.append(MemoryEntry(
                            incident_summary=item["text"],
                            root_cause=item["text"],
                            similarity_score=0.5,
                        ))
                return entries[:limit]
        except Exception as e:
            print(f"⚠️ Memory search failed: {e}")
            return []

    def build_augmented_context(
        self,
        current_logs: str,
        memory_matches: list[MemoryEntry],
        additional_context: str = "",
    ) -> str:
        """
        Build the memory-augmented context string to prepend to the LLM prompt.
        This is the key innovation: inject historical incident data to boost accuracy
        and slash input tokens by avoiding redundant analysis.
        """
        if not memory_matches:
            context = "No similar past incidents found in memory."
        else:
            context_parts = ["## Historical Incident Memory (from Mem0 graph store):"]
            for i, match in enumerate(memory_matches, 1):
                context_parts.append(
                    f"\n### Past Incident #{i} (similarity: {match.similarity_score:.2f}):\n"
                    f"{match.incident_summary}"
                )
            context = "\n".join(context_parts)

        if additional_context:
            context += f"\n\n## Additional Context:\n{additional_context}"

        return context

    async def get_all_memories(self) -> list[dict]:
        """Retrieve all stored memories for dashboard display"""
        try:
            if self.memory:
                result = self.memory.get_all(user_id="omni-sre-agent")
                return result.get("results", result) if isinstance(result, dict) else result
            else:
                return self._fallback_store
        except Exception as e:
            print(f"⚠️ Failed to retrieve memories: {e}")
            return []
