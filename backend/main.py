"""
Omni-SRE — Main FastAPI Application
Voice-Native Self-Healing LLMOps Platform
"""
import json
import uuid
import asyncio
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.models.schemas import (
    AnalyzeRequest, AnalyzeResponse, ExecuteRequest, ExecuteResponse,
    VoiceCommandRequest, AgentMessage, Incident, DiagnosisResult,
    RemediationPlan, SeverityLevel, ConversationRequest, ConversationResponse,
    TokenUsageStats
)
from backend.engine.diagnosis import DiagnosisEngine
from backend.memory.memory_manager import MemoryManager
from backend.executor.command_runner import CommandRunner
from backend.voice.voice_handler import VoiceHandler
from backend.conversation.conversation_manager import ConversationManager
from backend.demo.simulator import DEMO_SCENARIOS


# === Globals ===
diagnosis_engine: DiagnosisEngine = None
memory_manager: MemoryManager = None
command_runner: CommandRunner = None
voice_handler: VoiceHandler = None
connected_clients: list[WebSocket] = []
incidents_store: dict[str, Incident] = {}
conversation_sessions: dict[int, ConversationManager] = {}  # keyed by websocket id

# Token usage tracker (accumulated across all analyses)
token_tracker = {
    "total_prompt_tokens": 0,
    "total_completion_tokens": 0,
    "total_tokens": 0,
    "tokens_with_memory": 0,
    "tokens_without_memory_estimate": 0,
    "analysis_count": 0,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize all components on startup"""
    global diagnosis_engine, memory_manager, command_runner, voice_handler

    print("🚀 Omni-SRE Agent starting up...")
    diagnosis_engine = DiagnosisEngine(api_key=settings.mistral_api_key)
    memory_manager = MemoryManager(api_key=settings.mem0_api_key)
    command_runner = CommandRunner()
    voice_handler = VoiceHandler(
        mistral_api_key=settings.mistral_api_key,
        elevenlabs_api_key=settings.elevenlabs_api_key
    )
    print("✅ All engines initialized")

    yield

    print("🛑 Omni-SRE shutting down...")


app = FastAPI(
    title="Omni-SRE Agent",
    description="Voice-Native Self-Healing LLMOps Platform",
    version="1.0.0",
    lifespan=lifespan
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Health & Status
# ============================================================

@app.get("/api/health")
async def health_check():
    return {
        "status": "operational",
        "agent": "Omni-SRE",
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {
            "diagnosis_engine": diagnosis_engine is not None,
            "memory_manager": memory_manager is not None,
            "command_runner": command_runner is not None,
            "voice_handler": voice_handler is not None,
        }
    }


# ============================================================
# Core Analysis Endpoint
# ============================================================

@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_logs(request: AnalyzeRequest):
    """
    Primary endpoint: ingest logs → query memory → diagnose → propose remediation
    """
    incident_id = str(uuid.uuid4())[:8]

    # Step 1: Query memory for similar past incidents
    memory_matches = await memory_manager.search_similar(request.logs)

    # Step 2: Build memory-augmented context
    augmented_context = memory_manager.build_augmented_context(
        current_logs=request.logs,
        memory_matches=memory_matches,
        additional_context=request.additional_context
    )

    # Step 3: Run diagnosis via Mistral Large
    diagnosis = await diagnosis_engine.analyze_logs(
        logs=request.logs,
        context=augmented_context,
        service_name=request.service_name
    )

    # Step 4: Propose remediation
    remediation = await diagnosis_engine.propose_remediation(diagnosis)

    # Step 5: Track token usage
    diag_tokens = diagnosis_engine.last_token_usage
    actual_tokens = diag_tokens.get("total_tokens", 0)
    memory_hit = len(memory_matches) > 0
    # Estimate: without memory, we'd need ~3-5x more tokens to re-analyze history
    memory_multiplier = 1 + (min(len(memory_matches), 5) * 0.8) if memory_hit else 1
    estimated_without_memory = int(actual_tokens * memory_multiplier)

    token_tracker["total_prompt_tokens"] += diag_tokens.get("prompt_tokens", 0)
    token_tracker["total_completion_tokens"] += diag_tokens.get("completion_tokens", 0)
    token_tracker["total_tokens"] += actual_tokens
    token_tracker["tokens_with_memory"] += actual_tokens
    token_tracker["tokens_without_memory_estimate"] += estimated_without_memory
    token_tracker["analysis_count"] += 1

    token_data = {
        "prompt_tokens": diag_tokens.get("prompt_tokens", 0),
        "completion_tokens": diag_tokens.get("completion_tokens", 0),
        "total_tokens": actual_tokens,
        "tokens_saved": max(0, estimated_without_memory - actual_tokens),
        "memory_hits": len(memory_matches),
        "savings_percentage": round((1 - actual_tokens / estimated_without_memory) * 100, 1) if estimated_without_memory > 0 else 0,
    }

    # Step 6: Store this incident in memory for future reference
    incident = Incident(
        id=incident_id,
        title=f"Incident {incident_id}: {diagnosis.summary[:60]}",
        logs=request.logs,
        diagnosis=diagnosis,
        remediation=remediation,
    )
    incidents_store[incident_id] = incident
    await memory_manager.store_incident(incident)

    # Step 7: Broadcast to connected WebSocket clients
    await broadcast(AgentMessage(
        type="diagnosis",
        data={
            "incident_id": incident_id,
            "diagnosis": diagnosis.model_dump(),
            "remediation": remediation.model_dump(),
            "memory_matches": [m.model_dump() for m in memory_matches],
            "token_usage": token_data,
        }
    ))

    return AnalyzeResponse(
        incident_id=incident_id,
        diagnosis=diagnosis,
        remediation=remediation,
        memory_matches=memory_matches,
        token_usage=token_data,
    )


# ============================================================
# Command Execution Endpoint
# ============================================================

@app.post("/api/execute", response_model=ExecuteResponse)
async def execute_command(request: ExecuteRequest):
    """
    Execute a remediation command — requires approval for destructive ops
    """
    is_destructive = command_runner.is_destructive(request.command)

    if is_destructive and not request.approved:
        await broadcast(AgentMessage(
            type="approval_request",
            data={
                "command": request.command,
                "incident_id": request.incident_id,
                "reason": "This command modifies production state and requires explicit approval.",
            }
        ))
        return ExecuteResponse(
            success=False,
            requires_approval=True,
            command=request.command,
            output="⚠️ Destructive action detected. Awaiting human approval."
        )

    result = await command_runner.execute(request.command)

    await broadcast(AgentMessage(
        type="execution",
        data={
            "command": request.command,
            "output": result["output"],
            "success": result["success"],
            "incident_id": request.incident_id,
        }
    ))

    return ExecuteResponse(
        success=result["success"],
        output=result["output"],
        command=request.command
    )


# ============================================================
# Incidents
# ============================================================

@app.get("/api/incidents")
async def list_incidents():
    return {
        "incidents": [
            inc.model_dump() for inc in incidents_store.values()
        ]
    }


@app.get("/api/incidents/{incident_id}")
async def get_incident(incident_id: str):
    if incident_id not in incidents_store:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incidents_store[incident_id].model_dump()


# ============================================================
# Voice Command Endpoint
# ============================================================

@app.post("/api/voice")
async def process_voice(request: VoiceCommandRequest):
    """
    Process voice input → extract intent → route to appropriate function
    """
    if request.text:
        # Text fallback mode
        result = await voice_handler.process_text_command(request.text)
    elif request.audio_base64:
        # Audio mode
        result = await voice_handler.process_audio(request.audio_base64)
    else:
        raise HTTPException(status_code=400, detail="Provide audio_base64 or text input")

    # Route the extracted intent
    if result.get("intent") == "analyze":
        analyze_req = AnalyzeRequest(
            logs=result.get("logs", ""),
            service_name=result.get("service_name", ""),
            additional_context=result.get("context", "")
        )
        response = await analyze_logs(analyze_req)
        return {
            "voice_response": result.get("response_text", ""),
            "intent": "analyze",
            "analysis": response.model_dump()
        }
    elif result.get("intent") == "execute":
        exec_req = ExecuteRequest(
            command=result.get("command", ""),
            approved=result.get("approved", False)
        )
        response = await execute_command(exec_req)
        return {
            "voice_response": result.get("response_text", ""),
            "intent": "execute",
            "execution": response.model_dump()
        }
    else:
        return {
            "voice_response": result.get("response_text", "I understood your command."),
            "intent": result.get("intent", "chat"),
            "data": result
        }


# ============================================================
# WebSocket — Real-time Agent Stream
# ============================================================

@app.websocket("/ws/agent")
async def websocket_agent(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    ws_id = id(websocket)
    conversation_sessions[ws_id] = ConversationManager()
    print(f"🔌 Client connected. Total: {len(connected_clients)}")

    # Send welcome message
    await websocket.send_json(AgentMessage(
        type="status",
        data={"message": "Omni-SRE Agent connected. Ready for commands."}
    ).model_dump(mode="json"))

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            conv = conversation_sessions.get(ws_id)

            # Handle incoming WebSocket commands
            if message.get("type") == "voice_text":
                text = message.get("text", "")
                # Pass conversation history for context-aware intent detection
                history = conv.get_history() if conv else None
                result = await voice_handler.process_text_command(text, conversation_history=history)

                intent = result.get("intent", "chat")

                # Handle follow-up intent via conversation manager
                if intent == "follow_up" and conv and conv.last_diagnosis:
                    follow_up_result = await conv.follow_up(
                        client=diagnosis_engine.client,
                        model=diagnosis_engine.model,
                        user_question=text,
                    )
                    await websocket.send_json(AgentMessage(
                        type="conversation",
                        data={
                            "response_text": follow_up_result.get("response_text", ""),
                            "action": follow_up_result.get("action"),
                            "suggested_commands": follow_up_result.get("suggested_commands", []),
                            "token_usage": follow_up_result.get("token_usage", {}),
                            "is_follow_up": True,
                        }
                    ).model_dump(mode="json"))

                elif intent == "analyze":
                    # Auto-trigger analysis from voice command
                    service_name = result.get("service_name", "")
                    logs = result.get("logs", "")

                    # Match voice command to demo scenarios for realistic logs
                    if not logs or len(logs) < 50:
                        spoken_text_lower = text.lower()
                        for scenario in DEMO_SCENARIOS:
                            svc = scenario["service_name"].lower()
                            title_lower = scenario["title"].lower()
                            # Match by service name keywords
                            if any(kw in spoken_text_lower for kw in svc.replace("-", " ").split()):
                                logs = scenario["logs"]
                                service_name = service_name or scenario["service_name"]
                                print(f"🎤 Voice matched scenario: {scenario['title']}")
                                break
                        # Fallback to first scenario if no match
                        if not logs or len(logs) < 50:
                            logs = DEMO_SCENARIOS[0]["logs"]
                            service_name = service_name or DEMO_SCENARIOS[0]["service_name"]
                            print(f"🎤 Voice fallback to scenario: {DEMO_SCENARIOS[0]['title']}")

                    # Send immediate voice acknowledgment
                    ack_text = result.get("response_text", f"Analyzing {service_name}...")
                    await websocket.send_json(AgentMessage(
                        type="voice",
                        data={"response_text": ack_text}
                    ).model_dump(mode="json"))

                    analyze_req = AnalyzeRequest(
                        logs=logs,
                        service_name=service_name,
                        additional_context=result.get("context", text),
                    )
                    print(f"🎤 Running analysis for service: {service_name} ({len(logs)} chars of logs)")
                    response = await analyze_logs(analyze_req)
                    # Update conversation context
                    if conv:
                        resp_data = response.model_dump()
                        conv.set_incident_context(
                            incident_id=resp_data.get("incident_id", ""),
                            diagnosis=resp_data.get("diagnosis", {}),
                            remediation=resp_data.get("remediation", {}),
                        )
                        conv.add_message("user", text)
                        conv.add_message("assistant", f"Diagnosis complete: {resp_data.get('diagnosis', {}).get('summary', '')}")

                elif intent == "execute":
                    # Auto-trigger command execution from voice
                    cmd = result.get("command", "")
                    if cmd:
                        exec_req = ExecuteRequest(
                            command=cmd,
                            approved=result.get("approved", False),
                        )
                        response = await execute_command(exec_req)
                    else:
                        await websocket.send_json(AgentMessage(
                            type="voice",
                            data=result
                        ).model_dump(mode="json"))

                else:
                    # Regular voice command (chat, query_metrics, etc.)
                    if conv:
                        conv.add_message("user", text)
                        if result.get("response_text"):
                            conv.add_message("assistant", result["response_text"])
                    await websocket.send_json(AgentMessage(
                        type="voice",
                        data=result
                    ).model_dump(mode="json"))

            elif message.get("type") == "analyze":
                req = AnalyzeRequest(**message.get("data", {}))
                response = await analyze_logs(req)
                # Update conversation context with the new diagnosis
                if conv:
                    resp_data = response.model_dump()
                    conv.set_incident_context(
                        incident_id=resp_data.get("incident_id", ""),
                        diagnosis=resp_data.get("diagnosis", {}),
                        remediation=resp_data.get("remediation", {}),
                    )
                    conv.add_message("assistant", f"Diagnosis complete: {resp_data.get('diagnosis', {}).get('summary', '')}")

            elif message.get("type") == "execute":
                req = ExecuteRequest(**message.get("data", {}))
                response = await execute_command(req)
                await websocket.send_json(AgentMessage(
                    type="execution",
                    data=response.model_dump()
                ).model_dump(mode="json"))

            elif message.get("type") == "approve":
                # Re-execute with approval
                req = ExecuteRequest(
                    command=message.get("command", ""),
                    incident_id=message.get("incident_id", ""),
                    approved=True
                )
                response = await execute_command(req)
                await websocket.send_json(AgentMessage(
                    type="execution",
                    data=response.model_dump()
                ).model_dump(mode="json"))

    except WebSocketDisconnect:
        connected_clients.remove(websocket)
        conversation_sessions.pop(ws_id, None)
        print(f"🔌 Client disconnected. Total: {len(connected_clients)}")


async def broadcast(message: AgentMessage):
    """Broadcast a message to all connected WebSocket clients"""
    dead = []
    for client in connected_clients:
        try:
            await client.send_json(message.model_dump(mode="json"))
        except Exception:
            dead.append(client)
    for d in dead:
        connected_clients.remove(d)


# ============================================================
# Demo Endpoints
# ============================================================

from backend.demo.simulator import get_demo_scenario, get_all_scenarios

@app.get("/api/demo/scenarios")
async def list_demo_scenarios():
    return {"scenarios": get_all_scenarios()}


@app.post("/api/demo/trigger/{scenario_id}")
async def trigger_demo_scenario(scenario_id: str):
    """Trigger a demo incident scenario for demonstration"""
    scenario = get_demo_scenario(scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    await broadcast(AgentMessage(
        type="status",
        data={"message": f"🚨 ALERT: {scenario['title']}", "scenario": scenario}
    ))

    req = AnalyzeRequest(
        logs=scenario["logs"],
        service_name=scenario["service_name"],
        additional_context=f"Demo scenario: {scenario['title']}"
    )
    response = await analyze_logs(req)
    return {
        "scenario": scenario["title"],
        "analysis": response.model_dump()
    }


@app.get("/api/memory")
async def get_memories():
    """Get all stored memories for dashboard display"""
    memories = await memory_manager.get_all_memories()
    return {"memories": memories}


# ============================================================
# Conversation Follow-up Endpoint
# ============================================================

@app.post("/api/conversation")
async def conversation_follow_up(request: ConversationRequest):
    """Process a follow-up question about an active incident (REST fallback)"""
    # Find or create a default conversation session for REST
    conv_key = "rest-default"
    if conv_key not in conversation_sessions:
        conversation_sessions[conv_key] = ConversationManager()
    conv = conversation_sessions[conv_key]

    # If incident_id provided, load context
    if request.incident_id and request.incident_id in incidents_store:
        inc = incidents_store[request.incident_id]
        conv.set_incident_context(
            incident_id=inc.id,
            diagnosis=inc.diagnosis.model_dump() if inc.diagnosis else {},
            remediation=inc.remediation.model_dump() if inc.remediation else {},
        )

    if not conv.last_diagnosis:
        return ConversationResponse(
            response_text="No active incident context. Please analyze an incident first.",
            action="none",
        )

    result = await conv.follow_up(
        client=diagnosis_engine.client,
        model=diagnosis_engine.model,
        user_question=request.text,
    )

    return ConversationResponse(
        response_text=result.get("response_text", ""),
        action=result.get("action"),
        suggested_commands=result.get("suggested_commands", []),
        token_usage=result.get("token_usage", {}),
    )


# ============================================================
# Token Usage Stats Endpoint
# ============================================================

# Mistral pricing (approximate): $2/1M input, $6/1M output
MISTRAL_INPUT_PRICE_PER_TOKEN = 2.0 / 1_000_000
MISTRAL_OUTPUT_PRICE_PER_TOKEN = 6.0 / 1_000_000

@app.get("/api/stats/tokens")
async def get_token_stats():
    """Get accumulated token usage statistics with cost estimates"""
    total = token_tracker["total_tokens"]
    estimated_without = token_tracker["tokens_without_memory_estimate"]
    saved = max(0, estimated_without - total)
    savings_pct = round((saved / estimated_without * 100), 1) if estimated_without > 0 else 0

    prompt_cost = token_tracker["total_prompt_tokens"] * MISTRAL_INPUT_PRICE_PER_TOKEN
    completion_cost = token_tracker["total_completion_tokens"] * MISTRAL_OUTPUT_PRICE_PER_TOKEN
    actual_cost = prompt_cost + completion_cost
    estimated_cost_without = actual_cost * (estimated_without / total) if total > 0 else 0

    return TokenUsageStats(
        total_prompt_tokens=token_tracker["total_prompt_tokens"],
        total_completion_tokens=token_tracker["total_completion_tokens"],
        total_tokens=total,
        estimated_tokens_without_memory=estimated_without,
        tokens_saved=saved,
        savings_percentage=savings_pct,
        estimated_cost_usd=round(actual_cost, 4),
        estimated_savings_usd=round(max(0, estimated_cost_without - actual_cost), 4),
        analysis_count=token_tracker["analysis_count"],
    )


# ============================================================
# Serve Frontend Static Files
# ============================================================

import os
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")


# ============================================================
# Entry Point
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.debug
    )
