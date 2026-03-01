<div align="center">

# 🛡️ Omni-SRE

### Voice-Native Self-Healing LLMOps Platform

*Autonomous Level-1/Level-2 SRE agent powered by Mistral Large 3 + Mem0 long-term memory*

[![Built With](https://img.shields.io/badge/Built%20With-Mistral%20AI-7c3aed?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJ3aGl0ZSI+PGNpcmNsZSBjeD0iMTIiIGN5PSIxMiIgcj0iMTAiLz48L3N2Zz4=)](https://mistral.ai)
[![Memory](https://img.shields.io/badge/Memory-Mem0-10b981?style=for-the-badge)](https://mem0.ai)
[![Voice](https://img.shields.io/badge/Voice-Web%20Speech%20API-00f0ff?style=for-the-badge)](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API)
[![Hackathon](https://img.shields.io/badge/Mistral%20AI-Hackathon%202026-f59e0b?style=for-the-badge)](https://mistral.ai)

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [System Design (UML)](#-system-design-uml)
- [Workflow — End-to-End Pipeline](#-workflow--end-to-end-pipeline)
- [Real-World Use Cases](#-real-world-use-cases)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [API Reference](#-api-reference)
- [Demo Scenarios](#-demo-scenarios)
- [Security & Safety](#-security--safety)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🌐 Overview

**Omni-SRE** is an autonomous Site Reliability Engineering (SRE) agent that uses **voice commands** to analyze infrastructure incidents in real-time. It combines:

- **Mistral Large 3** (256k context) — for root cause analysis, severity grading, and remediation planning  
- **Mem0** — for long-term incident memory that reduces repeated analysis and slashes token costs  
- **Web Speech API** — for zero-latency, browser-native voice interaction (no third-party STT/TTS needed)  
- **Human-in-the-Loop (HITL)** — destructive remediation commands require explicit human approval before execution

### The Problem

Traditional SRE workflows involve manually scrolling through thousands of log lines, cross-referencing dashboards, and context-switching between tools—all while under the pressure of an active outage. This leads to **high Mean Time to Resolution (MTTR)**, **alert fatigue**, and **repetitive analysis** of previously solved issues.

### The Solution

Omni-SRE acts as a tireless Level-1/Level-2 SRE that:
1. **Ingests** raw logs, stack traces, and metrics
2. **Recalls** similar past incidents from long-term memory (Mem0)
3. **Diagnoses** root cause using Mistral Large 3 with cited evidence
4. **Proposes** step-by-step remediation with safety gates
5. **Executes** approved fixes with rollback plans

All through a **voice-first interface** — just say *"Omni, analyze the payment gateway crash."*

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| 🎙️ **Voice-Native** | Speak commands naturally — browser-based STT/TTS with zero latency |
| 🧠 **256k Context Window** | Mistral Large 3 processes massive log volumes in a single pass |
| 💾 **Long-Term Memory** | Mem0 stores incident history; reduces tokens by ~90% on recurring issues |
| 🔗 **D3.js Topology** | Interactive force-directed service dependency graph with live health states |
| 📊 **Confidence Gauge** | Animated radial gauge showing AI diagnosis confidence (0–100%) |
| ⚡ **Pipeline Indicator** | Live progress: Ingest → Memory → Diagnose → Remediate |
| 🛡️ **HITL Safety** | Destructive commands are blocked until a human approves them |
| 📋 **Evidence Citing** | Every diagnosis cites specific log lines — no hallucinations |
| 🔁 **WebSocket Streaming** | Real-time updates pushed to the dashboard as analysis progresses |
| 🎯 **LLM-as-a-Judge** | Independent severity evaluation across 4 dimensions |

---

## 🏗️ Architecture

### High-Level System Architecture

```mermaid
graph TB
    subgraph Frontend["🖥️ Frontend (Vanilla JS + D3.js)"]
        UI[Premium Dashboard]
        Voice[Web Speech API]
        Graph[D3.js Service Graph]
        Gauge[Confidence Gauge]
    end

    subgraph Backend["⚙️ Backend (FastAPI)"]
        API[REST API]
        WS[WebSocket Server]
        VH[Voice Handler]
    end

    subgraph Engine["🧠 Cognitive Engine"]
        DE[Diagnosis Engine]
        SP[System Prompts]
        SJ[Severity Judge]
    end

    subgraph Memory["💾 Memory Layer"]
        MM[Memory Manager]
        Mem0[(Mem0 Cloud)]
        FB[(Fallback Store)]
    end

    subgraph Executor["⚙️ Execution Layer"]
        CR[Command Runner]
        SB[Safety Sandbox]
        HITL{HITL Gate}
    end

    subgraph External["☁️ External APIs"]
        Mistral[Mistral Large 3]
        Mem0API[Mem0 API]
    end

    Voice -->|STT transcript| UI
    UI -->|HTTP/WS| API
    UI -->|WebSocket| WS
    API --> VH
    VH -->|Intent extraction| Mistral
    API -->|Logs + context| DE
    DE -->|Structured prompt| Mistral
    DE -->|Severity check| SJ
    SJ --> Mistral
    API -->|Search similar| MM
    MM --> Mem0API
    MM --> FB
    DE -->|Remediation plan| CR
    CR --> SB
    SB --> HITL
    HITL -->|Approved| CR
    WS -->|Real-time updates| UI
    UI --> Graph
    UI --> Gauge
```

### Data Flow Architecture

```mermaid
flowchart LR
    A[📡 Alert / Voice Command] --> B[🔌 FastAPI Ingestion]
    B --> C{Memory Search}
    C -->|Matches found| D[📦 Augmented Context]
    C -->|No matches| D
    D --> E[🧠 Mistral Large 3]
    E --> F[📋 Diagnosis Result]
    F --> G[⚖️ Severity Judge]
    G --> H[💊 Remediation Plan]
    H --> I{Destructive?}
    I -->|Yes| J[⚠️ HITL Approval]
    I -->|No| K[✅ Auto-Execute]
    J -->|Approved| K
    J -->|Rejected| L[🚫 Blocked]
    K --> M[📊 Dashboard Update]
    F --> N[💾 Store in Mem0]
    M --> O[🔊 Voice Feedback]
```

---

## 📐 System Design (UML)

### Class Diagram

```mermaid
classDiagram
    class FastAPIApp {
        +health_check()
        +analyze_logs(request)
        +execute_command(request)
        +process_voice(request)
        +websocket_agent(ws)
        +trigger_demo(scenario_id)
        -broadcast(message)
    }

    class DiagnosisEngine {
        -client: Mistral
        -model: str
        -last_token_usage: dict
        +analyze_logs(logs, context, service_name) DiagnosisResult
        +grade_severity(diagnosis) dict
        +propose_remediation(diagnosis) RemediationPlan
    }

    class MemoryManager {
        -memory: Memory
        -fallback_store: list
        -api_key: str
        +store_incident(incident)
        +search_similar(query, limit) list~MemoryEntry~
        +build_augmented_context(logs, matches, context) str
        +get_all_memories() list
    }

    class CommandRunner {
        -execution_history: list
        +is_destructive(command) bool
        +is_blocked(command) bool
        +is_safe(command) bool
        +execute(command, timeout) dict
        +get_history() list
    }

    class VoiceHandler {
        -client: Mistral
        +process_text_command(text) dict
        +process_audio(audio_base64) dict
        +generate_speech_response(text) dict
    }

    class DiagnosisResult {
        +root_cause: str
        +affected_services: list
        +evidence: list
        +severity: SeverityLevel
        +confidence: float
        +summary: str
    }

    class RemediationPlan {
        +steps: list~RemediationStep~
        +estimated_time_minutes: int
        +rollback_plan: str
    }

    class RemediationStep {
        +description: str
        +command: str
        +is_destructive: bool
        +requires_approval: bool
    }

    class Incident {
        +id: str
        +title: str
        +timestamp: datetime
        +logs: str
        +diagnosis: DiagnosisResult
        +remediation: RemediationPlan
        +resolved: bool
    }

    class SeverityLevel {
        <<enumeration>>
        P0: Critical
        P1: High
        P2: Medium
        P3: Low
        P4: Info
    }

    FastAPIApp --> DiagnosisEngine : uses
    FastAPIApp --> MemoryManager : uses
    FastAPIApp --> CommandRunner : uses
    FastAPIApp --> VoiceHandler : uses
    DiagnosisEngine --> DiagnosisResult : produces
    DiagnosisEngine --> RemediationPlan : produces
    RemediationPlan --> RemediationStep : contains
    DiagnosisResult --> SeverityLevel : uses
    MemoryManager --> Incident : stores
    Incident --> DiagnosisResult : has
    Incident --> RemediationPlan : has
```

### Sequence Diagram — Incident Analysis Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend (Browser)
    participant WS as WebSocket
    participant API as FastAPI
    participant MM as MemoryManager
    participant Mem0 as Mem0 Cloud
    participant DE as DiagnosisEngine
    participant LLM as Mistral Large 3
    participant CR as CommandRunner

    User->>FE: 🎙️ "Analyze payment gateway crash"
    FE->>FE: Web Speech API → text
    FE->>WS: voice_text: "analyze payment gateway crash"
    WS->>API: process_voice(text)
    API->>LLM: Extract intent (JSON)
    LLM-->>API: {intent: "analyze", service: "payment-gateway"}

    rect rgb(20, 20, 45)
        Note over API,Mem0: Step 1: Memory Lookup
        API->>MM: search_similar(logs)
        MM->>Mem0: Semantic search
        Mem0-->>MM: Past incidents (similarity scored)
        MM-->>API: MemoryEntry[]
    end

    rect rgb(20, 20, 45)
        Note over API,LLM: Step 2: Cognitive Diagnosis
        API->>MM: build_augmented_context(logs, matches)
        MM-->>API: Memory-augmented prompt
        API->>DE: analyze_logs(logs, context)
        DE->>LLM: System prompt + logs + memory context
        LLM-->>DE: JSON diagnosis (root cause, evidence, severity)
        DE-->>API: DiagnosisResult
    end

    rect rgb(20, 20, 45)
        Note over API,LLM: Step 3: Remediation Planning
        API->>DE: propose_remediation(diagnosis)
        DE->>LLM: Generate remediation steps
        LLM-->>DE: Steps with HITL flags
        DE-->>API: RemediationPlan
    end

    API->>MM: store_incident(incident)
    MM->>Mem0: Store for future recall

    API->>WS: broadcast(diagnosis + remediation)
    WS->>FE: Real-time update (WebSocket)

    FE->>FE: Update D3 graph (critical nodes turn red)
    FE->>FE: Animate confidence gauge
    FE->>FE: Render diagnosis card
    FE->>User: 🔊 "Incident diagnosed. Severity P1."

    opt Destructive Command
        FE->>User: ⚠️ "Approve kubectl rollout restart?"
        User->>FE: ✅ Approve
        FE->>WS: approve(command)
        WS->>API: execute(command, approved=true)
        API->>CR: execute(command)
        CR-->>API: {success: true, output: "..."}
        API->>WS: broadcast(execution result)
        WS->>FE: Update execution log
    end
```

---

## 🔄 Workflow — End-to-End Pipeline

```mermaid
stateDiagram-v2
    [*] --> Idle: System Ready

    Idle --> Ingestion: Alert received / Voice command
    
    state Ingestion {
        [*] --> ParseInput
        ParseInput --> ValidateLogs: Logs provided
        ParseInput --> ExtractIntent: Voice command
        ExtractIntent --> ValidateLogs: Intent = "analyze"
    }
    
    Ingestion --> MemoryRecall

    state MemoryRecall {
        [*] --> SearchMem0
        SearchMem0 --> FoundMatches: Similar incidents exist
        SearchMem0 --> NoMatches: First occurrence
        FoundMatches --> BuildContext: Augment with history
        NoMatches --> BuildContext: Raw logs only
    }

    MemoryRecall --> Diagnosis

    state Diagnosis {
        [*] --> SendToMistral
        SendToMistral --> ParseResponse: JSON response
        ParseResponse --> SeverityJudge: Grade incident
        SeverityJudge --> DiagnosisComplete
    }

    Diagnosis --> Remediation

    state Remediation {
        [*] --> GeneratePlan
        GeneratePlan --> ClassifySteps
        ClassifySteps --> SafeSteps: Read-only commands
        ClassifySteps --> DestructiveSteps: Write/delete commands
        DestructiveSteps --> HITLGate: Requires approval
        HITLGate --> Approved: ✅ Human approves
        HITLGate --> Rejected: ❌ Human rejects
        SafeSteps --> Execute
        Approved --> Execute
        Rejected --> [*]
    }

    Remediation --> StoreMemory: Save for future recall
    StoreMemory --> Dashboard: Update UI
    Dashboard --> Idle: Awaiting next incident
```

### Pipeline Steps Explained

| Step | Component | What Happens |
|------|-----------|-------------|
| **1. Ingest** | `main.py` | Raw logs or voice transcript enters the system via REST/WebSocket |
| **2. Memory** | `MemoryManager` | Mem0 semantic search finds similar past incidents (token savings ~90%) |
| **3. Diagnose** | `DiagnosisEngine` | Mistral Large 3 analyzes logs + memory context → root cause + evidence |
| **4. Judge** | `grade_severity()` | LLM-as-a-Judge rates blast radius, revenue impact, data risk, urgency |
| **5. Remediate** | `propose_remediation()` | AI generates step-by-step fix plan with HITL flags |
| **6. Execute** | `CommandRunner` | Approved commands run in a sandboxed subprocess |
| **7. Store** | `MemoryManager` | Incident stored in Mem0 for future retrieval |
| **8. Notify** | WebSocket → Frontend | Dashboard updates in real-time (graph, gauge, transcript) |

---

## 🌍 Real-World Use Cases

### Use Case 1: Production OOMKill at 3 AM

> **Scenario**: Your payment service pod gets OOMKilled during a batch reconciliation job at 3 AM. The on-call engineer is half-asleep.

**Without Omni-SRE**: Engineer wakes up → opens laptop → SSH into cluster → `kubectl logs` → manually reads 10,000 lines → cross-references Grafana → 45 minutes later identifies the root cause → another 20 minutes to remediate.

**With Omni-SRE**: PagerDuty triggers a webhook → Omni-SRE auto-analyzes the logs → recalls that this happened 3 months ago → diagnoses "unoptimized SQL query loading 847K records into memory" → proposes "add LIMIT clause + increase memory limit to 4Gi" → engineer approves via voice → MTTR: **2 minutes**.

```
🎙️ "Omni, what happened to the payment service?"
🤖 "Payment gateway pod was OOMKilled due to a batch reconciliation query
    loading 1.2 GiB of transaction data. I found a similar incident from
    January where the same query pattern caused the crash. Severity P1.
    I recommend adding pagination to the SQL query and increasing the
    memory limit. Shall I proceed?"
```

---

### Use Case 2: Cascading Redis Failure

> **Scenario**: Redis node-3 runs out of disk space → cluster goes down → inventory service loses cache → order service circuit breaker opens → 5 services go down in a cascade.

**With Omni-SRE**:
1. Omni-SRE traces the cascade **back to the root cause** (Redis disk full) despite receiving logs from the order service
2. The D3 graph shows Redis as **critical (red)** → Auth and User services as **affected (orange)**
3. Proposes: `(1) kubectl exec redis-node-3 -- redis-cli BGREWRITEAOF` → `(2) Free disk space` → `(3) Restart cluster`
4. Marks step 2 as destructive → waits for human approval

---

### Use Case 3: Auth Service Latency Spike

> **Scenario**: P99 latency on the auth service jumps to 28 seconds. Login is broken for 34% of users.

**With Omni-SRE**:
1. Identifies: missing index on `sessions.token_hash` + no vacuum since January
2. Past memory recall: "Similar latency spike happened in Q4 when the sessions table grew to 10GB"
3. Proposes: `CREATE INDEX CONCURRENTLY idx_sessions_token ON sessions(token_hash)` + `VACUUM ANALYZE sessions`
4. Confidence: **95%** — the same fix worked last time

---

### Use Case 4: Multi-Team Incident War Room

> **Scenario**: A major outage affects multiple services. SRE, Backend, and Platform teams are all in a Zoom call.

**With Omni-SRE on the shared screen**:
- **D3 Graph**: Everyone can see the blast radius in real-time — which services are critical, affected, and healthy
- **Voice Commands**: The incident commander speaks: *"Omni, check the status of the API gateway"*
- **Memory**: Recalls that a similar multi-service cascade happened last month and shows the resolution that worked
- **Execution Log**: Provides an audit trail of every command approved/rejected

---

### Use Case 5: SRE Knowledge Transfer & Training

> **Scenario**: A new SRE joins the team and has their first on-call rotation.

**With Omni-SRE**:
- The new engineer asks: *"Omni, what incidents have we had on the payment service?"*
- Mem0 surfaces the complete incident history with root causes and resolutions
- For any alert, the AI provides a step-by-step remediation plan with clear labels on what's safe vs. destructive
- The HITL gate ensures the new engineer can never accidentally run a dangerous command without approval

---

## 🧰 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Vanilla JS, D3.js, Web Speech API | Dashboard, visualizations, voice I/O |
| **Backend** | Python 3.11+, FastAPI, Uvicorn | REST API, WebSocket server |
| **LLM** | Mistral Large 3 (256k ctx) | Log analysis, severity grading, remediation |
| **Memory** | Mem0 (v1.1) | Long-term incident recall, semantic search |
| **Data Models** | Pydantic v2 | Request/response validation, type safety |
| **Execution** | asyncio subprocess | Sandboxed command execution with safety gates |
| **Visualization** | D3.js v7 | Force-directed graphs, animated SVG gauge |
| **Communication** | WebSocket | Real-time dashboard streaming |

---

## 📁 Project Structure

```
Hackathon/
├── .env                          # API keys (Mistral, Mem0)
├── .env.example                  # Template for environment variables
├── requirements.txt              # Python dependencies
│
├── backend/
│   ├── main.py                   # FastAPI app — REST + WebSocket endpoints
│   ├── config.py                 # Environment config loader (pydantic-settings)
│   │
│   ├── engine/
│   │   ├── diagnosis.py          # DiagnosisEngine — Mistral Large 3 wrapper
│   │   └── prompts.py            # System prompts (diagnosis, remediation, severity, voice)
│   │
│   ├── memory/
│   │   └── memory_manager.py     # MemoryManager — Mem0 + fallback store
│   │
│   ├── executor/
│   │   └── command_runner.py     # CommandRunner — sandboxed execution with HITL
│   │
│   ├── voice/
│   │   └── voice_handler.py      # VoiceHandler — intent extraction via Mistral
│   │
│   ├── models/
│   │   └── schemas.py            # Pydantic models (Incident, Diagnosis, etc.)
│   │
│   └── demo/
│       └── simulator.py          # 3 pre-built demo scenarios
│
└── frontend/
    ├── index.html                # Dashboard HTML (semantic, accessible)
    ├── styles.css                # Glassmorphism CSS design system
    └── app.js                    # React-style vanilla JS with Store pattern
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.11+**
- **Mistral AI API key** → [Get one here](https://console.mistral.ai/)
- **Mem0 API key** (optional) → [Sign up at mem0.ai](https://mem0.ai)
- **Chrome or Edge** (for Web Speech API voice features)

### Installation

```bash
# 1. Clone & enter the project
git clone <repo-url>
cd Hackathon

# 2. Create virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your API keys:
#   MISTRAL_API_KEY=your_key_here
#   MEM0_API_KEY=your_key_here (optional)
```

### Running

```bash
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Open **[http://localhost:8000](http://localhost:8000)** in Chrome/Edge.

### Quick Demo

1. Click **"OOM Kill — Payment"** → Watch the full pipeline animate
2. See the **D3 graph** light up (Payment = red, API Gateway = orange)
3. See the **confidence gauge** sweep to 100%
4. Read the **diagnosis card** with cited evidence
5. Click the **🎙️ mic button** → say *"Omni, analyze the auth service"*

---

## 📡 API Reference

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check — component status |
| `POST` | `/api/analyze` | Submit logs for diagnosis + remediation |
| `POST` | `/api/execute` | Execute a remediation command |
| `POST` | `/api/voice` | Process voice/text command |
| `GET` | `/api/incidents` | List all analyzed incidents |
| `GET` | `/api/incidents/{id}` | Get specific incident details |
| `GET` | `/api/memory` | Retrieve all stored memories |
| `GET` | `/api/demo/scenarios` | List available demo scenarios |
| `POST` | `/api/demo/trigger/{id}` | Trigger a demo scenario |

### WebSocket

**URL**: `ws://localhost:8000/ws/agent`

**Client → Server messages**:
```json
{"type": "voice_text", "text": "analyze the payment gateway crash"}
{"type": "analyze", "data": {"logs": "...", "service_name": "..."}}
{"type": "execute", "data": {"command": "kubectl get pods"}}
{"type": "approve", "command": "kubectl rollout restart deploy/payment"}
```

**Server → Client messages**:
```json
{"type": "status", "data": {"message": "Agent connected"}}
{"type": "diagnosis", "data": {"diagnosis": {...}, "remediation": {...}}}
{"type": "execution", "data": {"command": "...", "output": "...", "success": true}}
{"type": "approval_request", "data": {"command": "...", "reason": "..."}}
```

---

## 🎭 Demo Scenarios

| # | Scenario | Trigger | What It Demonstrates |
|---|----------|---------|---------------------|
| 1 | **OOM Kill** | `demo-oom-001` | Memory exhaustion from unoptimized SQL batch loading 847K records |
| 2 | **Latency Spike** | `demo-latency-002` | Missing DB index + connection pool exhaustion on auth service |
| 3 | **Cascade Failure** | `demo-crash-003` | Redis disk full → cluster down → circuit breakers open → 5 services impacted |

Each scenario includes realistic Kubernetes logs, stack traces, and metrics that Mistral Large 3 analyzes in a single pass.

---

## 🛡️ Security & Safety

### Command Execution Safety

```
┌─────────────────────────────────────────────────┐
│                Command Received                  │
└──────────────────┬──────────────────────────────┘
                   │
              ┌────▼────┐
              │ Blocked? │──── Yes ──→ 🚫 REJECTED (rm -rf /, fork bombs)
              └────┬────┘
                   │ No
              ┌────▼────────┐
              │ Destructive? │──── Yes ──→ ⚠️ HITL APPROVAL REQUIRED
              └────┬────────┘             │
                   │ No                   ├── ✅ Approved → Execute
              ┌────▼───┐                  └── ❌ Rejected → Blocked
              │  Safe?  │
              └────┬───┘
                   │ Yes
              ┌────▼──────┐
              │  Execute   │
              └───────────┘
```

**Three-tier safety model**:

| Tier | Action | Examples |
|------|--------|---------|
| ✅ **Safe** (auto-execute) | Read-only operations | `kubectl get pods`, `docker logs`, `curl` |
| ⚠️ **Destructive** (human approval) | State-modifying operations | `kubectl delete pod`, `systemctl restart`, `DROP TABLE` |
| 🚫 **Blocked** (never executed) | Catastrophic operations | `rm -rf /`, fork bombs, raw disk writes |

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m 'Add my feature'`
4. Push to the branch: `git push origin feature/my-feature`
5. Open a Pull Request

---

## 📄 License

This project was built for the **Mistral AI Hackathon 2026**.

---

<div align="center">

**Built with ❤️ for the Mistral AI Hackathon 2026**

*Powered by Mistral Large 3 · Mem0 · Web Speech API · D3.js*

</div>
