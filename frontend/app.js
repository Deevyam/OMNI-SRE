/**
 * Omni-SRE — Premium React-Style Vanilla Dashboard
 * Component-based architecture with centralized state store
 * Optimized DOM rendering with DocumentFragments
 */

// ============================================
// GLOBAL STORE (React-like state management)
// ============================================
const Store = {
    _state: {
        connected: false,
        listening: false,
        incidents: [],
        memories: [],
        executions: [],
        pipeline: { ingest: false, memory: false, diagnose: false, remediate: false },
        confidence: 0,
        mttr: null,
        tokensSaved: 0,
        severity: null,
        // Multi-turn conversation state
        lastIncidentId: null,
        lastDiagnosis: null,
        conversationHistory: [],
        // Token tracking state
        tokenStats: { analyses: 0, tokensUsed: 0, tokensSaved: 0, costSaved: 0, savingsPct: 0, costWith: 0, costWithout: 0 },
    },
    _listeners: new Map(),

    get(key) { return this._state[key]; },
    set(key, value) {
        this._state[key] = value;
        if (this._listeners.has(key)) {
            this._listeners.get(key).forEach(fn => fn(value));
        }
    },
    on(key, fn) {
        if (!this._listeners.has(key)) this._listeners.set(key, []);
        this._listeners.get(key).push(fn);
    },
};

// ============================================
// CONFIG
// ============================================
const API_BASE = window.location.origin;
const WS_URL = `ws://${window.location.host}/ws/agent`;

// ============================================
// DOM CACHE (avoids repeated querySelector)
// ============================================
const DOM = {};
function cacheDOM() {
    const ids = [
        'connection-status', 'ws-status', 'voice-btn', 'voice-status',
        'text-input', 'send-btn', 'transcript-area', 'diagnosis-stream',
        'memory-timeline', 'execution-log', 'approval-modal',
        'approval-reason', 'approval-command', 'approve-btn', 'reject-btn',
        'mttr-value', 'tokens-saved', 'active-severity',
        'voice-canvas', 'service-graph', 'confidence-gauge',
        'gauge-label', 'gauge-sublabel', 'pipeline-steps',
        'particle-canvas', 'empty-state',
        // Token savings elements
        'stat-analyses', 'stat-tokens-used', 'stat-tokens-saved', 'stat-cost-saved',
        'savings-pct', 'savings-fill', 'cost-with', 'cost-without',
    ];
    ids.forEach(id => DOM[id] = document.getElementById(id));
}

// ============================================
// PARTICLE BACKGROUND (optimized with RAF)
// ============================================
function initParticles() {
    const canvas = DOM['particle-canvas'];
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let w, h, particles = [];

    function resize() {
        w = canvas.width = window.innerWidth;
        h = canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener('resize', resize);

    // Create particles
    for (let i = 0; i < 80; i++) {
        particles.push({
            x: Math.random() * w,
            y: Math.random() * h,
            vx: (Math.random() - 0.5) * 0.3,
            vy: (Math.random() - 0.5) * 0.3,
            r: Math.random() * 1.5 + 0.5,
            alpha: Math.random() * 0.15 + 0.03,
        });
    }

    function draw() {
        ctx.clearRect(0, 0, w, h);

        // Draw connections
        ctx.strokeStyle = 'rgba(0, 240, 255, 0.03)';
        ctx.lineWidth = 0.5;
        for (let i = 0; i < particles.length; i++) {
            for (let j = i + 1; j < particles.length; j++) {
                const dx = particles[i].x - particles[j].x;
                const dy = particles[i].y - particles[j].y;
                const dist = dx * dx + dy * dy;
                if (dist < 15000) {
                    ctx.beginPath();
                    ctx.moveTo(particles[i].x, particles[i].y);
                    ctx.lineTo(particles[j].x, particles[j].y);
                    ctx.stroke();
                }
            }
        }

        // Draw & move particles
        for (const p of particles) {
            ctx.fillStyle = `rgba(0, 240, 255, ${p.alpha})`;
            ctx.beginPath();
            ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
            ctx.fill();

            p.x += p.vx;
            p.y += p.vy;
            if (p.x < 0 || p.x > w) p.vx *= -1;
            if (p.y < 0 || p.y > h) p.vy *= -1;
        }

        requestAnimationFrame(draw);
    }
    requestAnimationFrame(draw);
}

// ============================================
// VOICE WAVEFORM
// ============================================
let audioContext, analyser, dataArray, waveFrameId;

function initWaveform() {
    const canvas = DOM['voice-canvas'];
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;

    function drawIdle() {
        ctx.clearRect(0, 0, W, H);
        ctx.strokeStyle = 'rgba(0, 240, 255, 0.15)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(0, H / 2);
        const t = Date.now() * 0.002;
        for (let x = 0; x < W; x++) {
            ctx.lineTo(x, H / 2 + Math.sin(x * 0.025 + t) * 4);
        }
        ctx.stroke();
        if (!Store.get('listening')) waveFrameId = requestAnimationFrame(drawIdle);
    }
    drawIdle();
}

function startWaveform(stream) {
    audioContext = new (window.AudioContext || window.webkitAudioContext)();
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 256;
    audioContext.createMediaStreamSource(stream).connect(analyser);
    dataArray = new Uint8Array(analyser.frequencyBinCount);

    const canvas = DOM['voice-canvas'];
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;

    function draw() {
        if (!Store.get('listening')) return;
        analyser.getByteTimeDomainData(dataArray);
        ctx.clearRect(0, 0, W, H);

        const gradient = ctx.createLinearGradient(0, 0, W, 0);
        gradient.addColorStop(0, '#00f0ff');
        gradient.addColorStop(0.5, '#7c3aed');
        gradient.addColorStop(1, '#00f0ff');
        ctx.strokeStyle = gradient;
        ctx.lineWidth = 2;
        ctx.beginPath();

        const sliceW = W / dataArray.length;
        let x = 0;
        for (let i = 0; i < dataArray.length; i++) {
            const y = (dataArray[i] / 128.0) * H / 2;
            i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
            x += sliceW;
        }
        ctx.lineTo(W, H / 2);
        ctx.stroke();
        waveFrameId = requestAnimationFrame(draw);
    }
    draw();
}

function stopWaveform() {
    if (audioContext) { audioContext.close(); audioContext = null; }
    cancelAnimationFrame(waveFrameId);
    initWaveform();
}

// ============================================
// WEBSOCKET (with auto-reconnect)
// ============================================
let ws = null;

function connectWS() {
    ws = new WebSocket(WS_URL);

    ws.onopen = () => {
        Store.set('connected', true);
        DOM['connection-status'].classList.add('connected');
        DOM['connection-status'].querySelector('.status-label').textContent = 'Agent Online';
        DOM['ws-status'].textContent = 'connected';
        DOM['ws-status'].style.color = '#10b981';
    };

    ws.onclose = () => {
        Store.set('connected', false);
        DOM['connection-status'].classList.remove('connected');
        DOM['connection-status'].querySelector('.status-label').textContent = 'Reconnecting...';
        DOM['ws-status'].textContent = 'disconnected';
        DOM['ws-status'].style.color = '#ef4444';
        setTimeout(connectWS, 3000);
    };

    ws.onerror = () => {
        DOM['ws-status'].textContent = 'error';
        DOM['ws-status'].style.color = '#ef4444';
    };

    ws.onmessage = (event) => handleMessage(JSON.parse(event.data));
}

// ============================================
// MESSAGE HANDLER
// ============================================
function handleMessage(msg) {
    switch (msg.type) {
        case 'status':
            addTranscript('agent', msg.data.message || 'Agent status update');
            break;
        case 'voice':
            addTranscript('agent', msg.data.response_text || 'Command processed');
            speak(msg.data.response_text);
            break;
        case 'diagnosis':
            renderDiagnosis(msg.data);
            break;
        case 'execution':
            renderExecution(msg.data);
            break;
        case 'approval_request':
            showApprovalModal(msg.data);
            break;
        case 'conversation':
            renderConversation(msg.data);
            break;
    }
}

// ============================================
// VOICE RECOGNITION (Web Speech API)
// ============================================
let recognition = null;
let intentionallyStopped = false;
let micStream = null;
const synthesis = window.speechSynthesis;

function initSpeech() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
        DOM['voice-status'].textContent = 'Speech not supported — use Chrome or Edge';
        DOM['voice-btn'].style.opacity = '0.4';
        DOM['voice-btn'].style.pointerEvents = 'none';
        return;
    }

    recognition = new SR();
    recognition.continuous = false;      // Use single-utterance mode for reliability
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
        let finalText = '', interimText = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
            if (event.results[i].isFinal) finalText += event.results[i][0].transcript;
            else interimText += event.results[i][0].transcript;
        }
        if (interimText) DOM['voice-status'].textContent = `Hearing: "${interimText}"`;
        if (finalText) {
            console.log('🎤 Voice recognized:', finalText.trim());
            processCommand(finalText.trim());
            DOM['voice-status'].textContent = 'Processing...';
        }
    };

    recognition.onend = () => {
        console.log('🎤 recognition.onend | listening:', Store.get('listening'), '| stopped:', intentionallyStopped);
        if (Store.get('listening') && !intentionallyStopped) {
            // Restart with a small delay to avoid browser throttling
            setTimeout(() => {
                if (!Store.get('listening') || intentionallyStopped) return;
                try {
                    recognition.start();
                    console.log('🎤 Restarted recognition');
                    DOM['voice-status'].textContent = 'Listening... (speak again or click to stop)';
                } catch (e) {
                    console.warn('🎤 Restart failed:', e.message);
                    doStopListening();
                }
            }, 300);
            return;
        }
        doStopListening();
    };

    recognition.onerror = (event) => {
        console.warn('🎤 Speech error:', event.error);
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
            DOM['voice-status'].textContent = '🚫 Microphone blocked — allow in browser settings';
            doStopListening();
        } else if (event.error === 'no-speech') {
            // This is normal — just means silence. Let onend handle restart.
            DOM['voice-status'].textContent = 'No speech detected — listening...';
        } else if (event.error === 'aborted') {
            // Browser aborted — don't force stop, let onend retry
            console.log('🎤 Recognition aborted, will auto-restart');
        } else if (event.error === 'network') {
            DOM['voice-status'].textContent = '⚠️ Network error — speech API needs internet';
            doStopListening();
        } else {
            DOM['voice-status'].textContent = `⚠️ Error: ${event.error}`;
        }
    };
}

async function startListening() {
    if (!recognition) return;

    intentionallyStopped = false;
    Store.set('listening', true);
    DOM['voice-btn'].classList.add('listening');
    DOM['voice-status'].textContent = 'Listening...';

    // Start speech recognition FIRST (it has its own mic access)
    try {
        recognition.start();
        console.log('🎤 Recognition started');
    } catch (e) {
        console.error('🎤 Could not start recognition:', e.message);
        DOM['voice-status'].textContent = '⚠️ Could not start — try again';
        doStopListening();
        return;
    }

    // Then optionally start waveform visualization (separate mic stream)
    try {
        micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        startWaveform(micStream);
    } catch (e) {
        // Waveform is cosmetic — recognition still works without it
        console.warn('🎤 Waveform mic failed (cosmetic only):', e.message);
    }
}

function doStopListening() {
    Store.set('listening', false);
    intentionallyStopped = true;
    DOM['voice-btn'].classList.remove('listening');
    DOM['voice-status'].textContent = 'Press to speak';
    stopWaveform();
    if (micStream) { micStream.getTracks().forEach(t => t.stop()); micStream = null; }
}

function toggleListening() {
    if (Store.get('listening')) {
        intentionallyStopped = true;
        try { recognition.stop(); } catch (e) { }
        doStopListening();
    } else {
        startListening();
    }
}

// ============================================
// COMMAND PROCESSING
// ============================================
async function processCommand(text) {
    console.log('📤 Sending command:', text, '| WS state:', ws?.readyState);
    addTranscript('user', text);
    DOM['voice-status'].textContent = 'Processing...';

    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'voice_text', text }));
    } else {
        try {
            const res = await fetch(`${API_BASE}/api/voice`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text }),
            });
            const data = await res.json();
            addTranscript('agent', data.voice_response || 'Command received');
            speak(data.voice_response);
            if (data.analysis) renderDiagnosis(data.analysis);
            if (data.execution) renderExecution(data.execution);
        } catch (e) {
            addTranscript('agent', `Error: ${e.message}`);
        }
    }
}

async function processTextInput() {
    const text = DOM['text-input'].value.trim();
    if (!text) return;
    DOM['text-input'].value = '';
    await processCommand(text);
}

// ============================================
// TTS
// ============================================
function speak(text) {
    if (!text || !synthesis) return;
    synthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 1.1; u.pitch = 0.9;
    const voices = synthesis.getVoices();
    const preferred = voices.find(v => v.name.includes('Google') || v.name.includes('Natural'));
    if (preferred) u.voice = preferred;
    synthesis.speak(u);
}

// ============================================
// PIPELINE INDICATOR
// ============================================
function setPipelineStep(step) {
    const steps = ['ingest', 'memory', 'diagnose', 'remediate'];
    const stepIdx = steps.indexOf(step);
    document.querySelectorAll('.pipe-step').forEach((el, i) => {
        el.classList.remove('active', 'done');
        if (i < stepIdx) el.classList.add('done');
        else if (i === stepIdx) el.classList.add('active');
    });
}

function resetPipeline() {
    document.querySelectorAll('.pipe-step').forEach(el => {
        el.classList.remove('active', 'done');
    });
}

// ============================================
// UI RENDERING — Optimized with DocumentFragments
// ============================================
let incidentCount = 0;
let startTime = null;

function addTranscript(role, text) {
    const area = DOM['transcript-area'];
    const ph = area.querySelector('.transcript-placeholder');
    if (ph) ph.remove();

    const div = document.createElement('div');
    div.className = `transcript-msg ${role}`;
    div.textContent = `${role === 'user' ? '🗣️ You' : '🤖 Omni'}: ${text}`;
    area.appendChild(div);
    area.scrollTop = area.scrollHeight;
}

function renderDiagnosis(data) {
    const stream = DOM['diagnosis-stream'];
    const empty = DOM['empty-state'];
    if (empty) empty.remove();

    startTime = startTime || Date.now();
    incidentCount++;

    const d = data.diagnosis || data;
    const r = data.remediation || {};
    const memories = data.memory_matches || [];
    const incId = data.incident_id || `INC-${incidentCount}`;

    // Update metrics
    const mttr = ((Date.now() - startTime) / 1000).toFixed(1);
    DOM['mttr-value'].textContent = `${mttr}s`;
    Store.set('mttr', mttr);

    if (memories.length > 0) {
        const ts = Math.min(90, memories.length * 26);
        DOM['tokens-saved'].textContent = `~${ts}%`;
        Store.set('tokensSaved', ts);
    }

    const sevSpan = DOM['active-severity'].querySelector('.metric-value');
    sevSpan.textContent = d.severity || 'P2';
    sevSpan.style.color = getSeverityColor(d.severity);
    Store.set('severity', d.severity);

    // Pipeline animation
    setPipelineStep('remediate');
    setTimeout(() => {
        document.querySelectorAll('.pipe-step').forEach(el => el.classList.add('done'));
    }, 800);

    // Build card with DocumentFragment for performance
    const card = document.createElement('div');
    card.className = 'diagnosis-card';
    card.innerHTML = buildDiagnosisHTML(incId, d, r);
    stream.prepend(card);

    // Render memory matches
    if (memories.length > 0) renderMemories(memories);

    // Update D3 visualizations
    updateServiceGraph(d.affected_services || []);
    updateConfidenceGauge(d.confidence || 0);

    // Track incident context for follow-ups
    Store.set('lastIncidentId', data.incident_id || incId);
    Store.set('lastDiagnosis', d);

    // Update token stats if available
    if (data.token_usage) {
        renderTokenStats(data.token_usage);
    }

    // Voice feedback (text only — voice handler already speaks for voice commands)
    addTranscript('agent', `🧠 Diagnosis complete: ${d.summary}`);
}

function buildDiagnosisHTML(incId, d, r) {
    return `
        <div class="card-header">
            <span class="card-title">📋 ${incId}: ${d.summary || 'Incident Analysis'}</span>
            <span class="severity-badge severity-${d.severity || 'P2'}">${d.severity || 'P2'}</span>
        </div>
        <div class="card-section">
            <div class="card-section-title">Root Cause</div>
            <p>${d.root_cause || 'Analyzing...'}</p>
        </div>
        <div class="card-section">
            <div class="card-section-title">Affected Services</div>
            <div class="services-tags">
                ${(d.affected_services || []).map(s => `<span class="service-tag">${s}</span>`).join('')}
            </div>
        </div>
        <div class="card-section">
            <div class="card-section-title">Evidence (cited from logs)</div>
            <ul class="evidence-list">
                ${(d.evidence || []).slice(0, 5).map(e => `<li>${escapeHtml(e)}</li>`).join('')}
            </ul>
        </div>
        <div class="card-section">
            <div class="card-section-title">Confidence</div>
            <div class="confidence-bar">
                <div class="confidence-fill" style="width: ${(d.confidence || 0.5) * 100}%"></div>
            </div>
            <div style="font-size:10px;color:var(--text-dim);margin-top:3px;font-family:var(--font-mono)">
                ${((d.confidence || 0.5) * 100).toFixed(0)}%
            </div>
        </div>
        ${r.steps ? `
        <div class="card-section">
            <div class="card-section-title">Remediation Plan (${r.estimated_time_minutes || '?'} min est.)</div>
            <div class="remediation-steps">
                ${(r.steps || []).map((step, i) => `
                    <div class="rem-step ${step.is_destructive ? 'destructive' : ''}">
                        <span class="rem-step-num">${i + 1}</span>
                        <div class="rem-step-content">
                            <div class="rem-step-desc">${step.description}</div>
                            ${step.command ? `<code class="rem-step-cmd ${step.is_destructive ? 'destructive-cmd' : ''}">${escapeHtml(step.command)}</code>` : ''}
                            ${step.requires_approval ? '<div class="rem-step-approval">⚠️ REQUIRES HUMAN APPROVAL</div>' : ''}
                        </div>
                    </div>
                `).join('')}
            </div>
            ${r.rollback_plan ? `
            <div style="margin-top:8px;padding:7px 10px;background:var(--bg-card);border-radius:var(--radius-sm);font-size:10px;">
                <span style="color:var(--orange);font-weight:700;">↩️ Rollback:</span>
                <span style="color:var(--text-secondary)">${r.rollback_plan}</span>
            </div>` : ''}
        </div>` : ''}
    `;
}

function renderMemories(memories) {
    const el = DOM['memory-timeline'];
    const emptyEl = el.querySelector('.memory-empty');
    if (emptyEl) emptyEl.remove();

    const fragment = document.createDocumentFragment();
    for (const m of memories) {
        const item = document.createElement('div');
        item.className = 'memory-item';
        item.innerHTML = `
            <div class="memory-item-title">📂 Past Incident</div>
            <div class="memory-item-text">${m.incident_summary || m.root_cause || 'Stored memory'}</div>
            <div class="memory-item-score">Similarity: ${((m.similarity_score || 0) * 100).toFixed(0)}%</div>
        `;
        fragment.appendChild(item);
    }
    el.prepend(fragment);
}

function renderExecution(data) {
    const el = DOM['execution-log'];
    const emptyEl = el.querySelector('.exec-empty');
    if (emptyEl) emptyEl.remove();

    const item = document.createElement('div');
    const status = data.requires_approval ? 'pending' : (data.success ? 'success' : 'error');
    item.className = `exec-item ${status}`;
    item.innerHTML = `
        <div class="exec-cmd">$ ${escapeHtml(data.command || '')}</div>
        <div class="exec-output">${escapeHtml(data.output || '')}</div>
    `;
    el.prepend(item);
}

function showApprovalModal(data) {
    DOM['approval-reason'].textContent = data.reason || 'Destructive action requires approval.';
    DOM['approval-command'].textContent = data.command || '';
    DOM['approval-modal'].style.display = 'flex';
    DOM['approval-modal']._data = data;
    speak('Warning. Destructive action detected. Please approve or reject.');
}

function hideApprovalModal() {
    DOM['approval-modal'].style.display = 'none';
    DOM['approval-modal']._data = null;
}

// ============================================
// DEMO SCENARIO TRIGGERS
// ============================================
async function triggerDemo(scenarioId) {
    const stream = DOM['diagnosis-stream'];
    const empty = DOM['empty-state'];
    if (empty) empty.remove();

    // Pipeline animation
    setPipelineStep('ingest');
    setTimeout(() => setPipelineStep('memory'), 800);
    setTimeout(() => setPipelineStep('diagnose'), 1600);

    const loadingCard = document.createElement('div');
    loadingCard.className = 'diagnosis-card loading';
    loadingCard.id = 'loading-card';
    loadingCard.innerHTML = `
        <div class="card-header">
            <span class="card-title">🔍 Analyzing incident...</span>
            <span class="loading-spinner"></span>
        </div>
        <div class="card-section">
            <p style="color:var(--text-dim)">
                Querying Mem0 memory → Sending to Mistral Large 3 (256k ctx) → Generating diagnosis...
            </p>
        </div>
    `;
    stream.prepend(loadingCard);

    addTranscript('agent', '🚨 Alert received! Initiating cognitive diagnosis pipeline...');
    speak('Alert received. Initiating diagnosis.');

    try {
        const res = await fetch(`${API_BASE}/api/demo/trigger/${scenarioId}`, { method: 'POST' });
        const data = await res.json();

        document.getElementById('loading-card')?.remove();
        if (data.analysis) renderDiagnosis(data.analysis);
    } catch (e) {
        document.getElementById('loading-card')?.remove();
        addTranscript('agent', `❌ Error: ${e.message}`);
        resetPipeline();
    }
}

// ============================================
// HELPERS
// ============================================
function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function getSeverityColor(sev) {
    return { P0: '#ef4444', P1: '#f59e0b', P2: '#fbbf24', P3: '#10b981', P4: '#3b82f6' }[sev] || '#a1a1aa';
}

// ============================================
// CONVERSATION FOLLOW-UP RENDERER
// ============================================
function renderConversation(data) {
    const text = data.response_text || 'Follow-up processed.';
    addTranscript('agent', `💬 ${text}`);
    speak(text);

    // Show suggested commands in the transcript
    const cmds = data.suggested_commands || [];
    if (cmds.length > 0) {
        const cmdText = cmds.map(c => `\`${c}\``).join(', ');
        addTranscript('agent', `💡 Suggested: ${cmdText}`);
    }

    // Update token usage if provided
    if (data.token_usage && data.token_usage.total_tokens) {
        const stats = Store.get('tokenStats');
        stats.tokensUsed += data.token_usage.total_tokens;
        Store.set('tokenStats', stats);
        if (DOM['stat-tokens-used']) {
            DOM['stat-tokens-used'].textContent = formatTokens(stats.tokensUsed);
        }
    }
}

// ============================================
// TOKEN STATS RENDERER
// ============================================

// Mistral pricing: ~$2/1M input, ~$6/1M output
const MISTRAL_INPUT_PRICE = 2.0 / 1_000_000;
const MISTRAL_OUTPUT_PRICE = 6.0 / 1_000_000;

function renderTokenStats(tokenData) {
    const stats = Store.get('tokenStats');
    stats.analyses += 1;
    stats.tokensUsed += tokenData.total_tokens || 0;
    stats.tokensSaved += tokenData.tokens_saved || 0;
    stats.savingsPct = tokenData.savings_percentage || 0;

    // Calculate costs
    const promptCost = (tokenData.prompt_tokens || 0) * MISTRAL_INPUT_PRICE;
    const completionCost = (tokenData.completion_tokens || 0) * MISTRAL_OUTPUT_PRICE;
    stats.costWith += promptCost + completionCost;
    const multiplier = tokenData.memory_hits > 0 ? 1 + (Math.min(tokenData.memory_hits, 5) * 0.8) : 1;
    stats.costWithout += (promptCost + completionCost) * multiplier;
    stats.costSaved = Math.max(0, stats.costWithout - stats.costWith);

    Store.set('tokenStats', stats);
    updateTokenUI(stats);
}

function updateTokenUI(stats) {
    // Animated counter updates
    if (DOM['stat-analyses']) animateText(DOM['stat-analyses'], stats.analyses);
    if (DOM['stat-tokens-used']) DOM['stat-tokens-used'].textContent = formatTokens(stats.tokensUsed);
    if (DOM['stat-tokens-saved']) DOM['stat-tokens-saved'].textContent = formatTokens(stats.tokensSaved);
    if (DOM['stat-cost-saved']) DOM['stat-cost-saved'].textContent = `$${stats.costSaved.toFixed(4)}`;

    // Savings bar
    const overallSavings = stats.costWithout > 0
        ? Math.round((1 - stats.costWith / stats.costWithout) * 100)
        : 0;
    if (DOM['savings-pct']) DOM['savings-pct'].textContent = `${overallSavings}%`;
    if (DOM['savings-fill']) {
        DOM['savings-fill'].style.width = `${Math.min(overallSavings, 100)}%`;
    }

    // Cost comparison
    if (DOM['cost-with']) DOM['cost-with'].textContent = `$${stats.costWith.toFixed(4)}`;
    if (DOM['cost-without']) DOM['cost-without'].textContent = `$${stats.costWithout.toFixed(4)}`;
}

function formatTokens(n) {
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
    if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
    return String(n);
}

function animateText(el, targetVal) {
    el.textContent = String(targetVal);
}

async function fetchTokenStats() {
    try {
        const res = await fetch(`${API_BASE}/api/stats/tokens`);
        if (res.ok) {
            const data = await res.json();
            if (data.analysis_count > 0) {
                const stats = Store.get('tokenStats');
                stats.analyses = data.analysis_count;
                stats.tokensUsed = data.total_tokens;
                stats.tokensSaved = data.tokens_saved;
                stats.savingsPct = data.savings_percentage;
                stats.costWith = data.estimated_cost_usd;
                stats.costSaved = data.estimated_savings_usd;
                stats.costWithout = data.estimated_cost_usd + data.estimated_savings_usd;
                Store.set('tokenStats', stats);
                updateTokenUI(stats);
            }
        }
    } catch (e) {
        // Silently fail — stats are optional
    }
}

// ============================================
// D3.js — SERVICE TOPOLOGY GRAPH
// ============================================
const topology = {
    nodes: [
        { id: 'api-gateway', label: 'API Gateway', group: 'ingress', status: 'healthy' },
        { id: 'auth-service', label: 'Auth', group: 'core', status: 'healthy' },
        { id: 'payment-service', label: 'Payment', group: 'core', status: 'healthy' },
        { id: 'user-service', label: 'Users', group: 'core', status: 'healthy' },
        { id: 'redis-cache', label: 'Redis', group: 'data', status: 'healthy' },
        { id: 'postgres-db', label: 'PostgreSQL', group: 'data', status: 'healthy' },
        { id: 'kafka-queue', label: 'Kafka', group: 'infra', status: 'healthy' },
        { id: 'k8s-ingress', label: 'K8s Ingress', group: 'infra', status: 'healthy' },
    ],
    links: [
        { source: 'k8s-ingress', target: 'api-gateway' },
        { source: 'api-gateway', target: 'auth-service' },
        { source: 'api-gateway', target: 'payment-service' },
        { source: 'api-gateway', target: 'user-service' },
        { source: 'auth-service', target: 'redis-cache' },
        { source: 'payment-service', target: 'postgres-db' },
        { source: 'payment-service', target: 'kafka-queue' },
        { source: 'user-service', target: 'postgres-db' },
        { source: 'user-service', target: 'redis-cache' },
    ],
};

let sim = null, gNodes, gLinks;

function initGraph() {
    const svgEl = DOM['service-graph'];
    if (!svgEl || typeof d3 === 'undefined') return;

    const rect = svgEl.getBoundingClientRect();
    const W = rect.width || 500, H = rect.height || 170;
    const svg = d3.select('#service-graph').attr('viewBox', `0 0 ${W} ${H}`);
    svg.selectAll('*').remove();

    const defs = svg.append('defs');
    const grad = defs.append('linearGradient').attr('id', 'lgr').attr('gradientUnits', 'userSpaceOnUse');
    grad.append('stop').attr('offset', '0%').attr('stop-color', '#00f0ff').attr('stop-opacity', 0.35);
    grad.append('stop').attr('offset', '100%').attr('stop-color', '#7c3aed').attr('stop-opacity', 0.35);

    sim = d3.forceSimulation(topology.nodes)
        .force('link', d3.forceLink(topology.links).id(d => d.id).distance(65))
        .force('charge', d3.forceManyBody().strength(-110))
        .force('center', d3.forceCenter(W / 2, H / 2))
        .force('collision', d3.forceCollide().radius(22));

    gLinks = svg.append('g').selectAll('line').data(topology.links)
        .enter().append('line').attr('class', 'link').attr('stroke', 'url(#lgr)');

    const nodeG = svg.append('g').selectAll('g').data(topology.nodes)
        .enter().append('g')
        .call(d3.drag().on('start', (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
            .on('drag', (e, d) => { d.fx = e.x; d.fy = e.y; })
            .on('end', (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null; }));

    gNodes = nodeG.append('circle')
        .attr('class', d => `node-circle node-glow-${d.status}`)
        .attr('r', d => d.group === 'ingress' ? 9 : d.group === 'data' ? 8 : 7)
        .attr('fill', d => statusColor(d.status));

    nodeG.append('text').attr('class', 'node-label').attr('dy', 18).text(d => d.label);

    sim.on('tick', () => {
        gLinks.attr('x1', d => d.source.x).attr('y1', d => d.source.y)
            .attr('x2', d => d.target.x).attr('y2', d => d.target.y);
        nodeG.attr('transform', d => {
            d.x = Math.max(14, Math.min(W - 14, d.x));
            d.y = Math.max(14, Math.min(H - 14, d.y));
            return `translate(${d.x},${d.y})`;
        });
    });
}

function statusColor(s) {
    return { healthy: '#10b981', affected: '#f59e0b', critical: '#ef4444' }[s] || '#5e5e80';
}

function updateServiceGraph(affectedServices = []) {
    if (!gNodes) return;
    const aff = affectedServices.map(s => s.toLowerCase().replace(/[\s_-]+/g, '-'));

    topology.nodes.forEach(n => { n.status = 'healthy'; });

    // Pattern matching
    if (aff.some(a => a.includes('payment') || a.includes('oom'))) {
        setNodeStatus('payment-service', 'critical');
        setNodeStatus('postgres-db', 'affected');
        setNodeStatus('api-gateway', 'affected');
    }
    if (aff.some(a => a.includes('auth') || a.includes('latency'))) {
        setNodeStatus('auth-service', 'critical');
        setNodeStatus('redis-cache', 'affected');
        setNodeStatus('api-gateway', 'affected');
    }
    if (aff.some(a => a.includes('redis') || a.includes('cascade'))) {
        setNodeStatus('redis-cache', 'critical');
        setNodeStatus('auth-service', 'affected');
        setNodeStatus('user-service', 'affected');
    }

    // Generic matching
    aff.forEach(a => {
        topology.nodes.forEach(n => {
            if (n.id.includes(a) || n.label.toLowerCase().includes(a)) n.status = 'critical';
        });
    });

    gNodes.transition().duration(700)
        .attr('fill', d => statusColor(d.status))
        .attr('r', d => d.status === 'critical' ? 11 : d.status === 'affected' ? 9 : 7)
        .attr('class', d => `node-circle node-glow-${d.status}`);

    gLinks.transition().duration(500)
        .attr('stroke', d => {
            if (d.source.status === 'critical' || d.target.status === 'critical') return '#ef4444';
            if (d.source.status === 'affected' || d.target.status === 'affected') return '#f59e0b';
            return 'url(#lgr)';
        })
        .attr('stroke-opacity', d =>
            (d.source.status === 'critical' || d.target.status === 'critical') ? 0.75 : 0.35
        );

    if (sim) sim.alpha(0.25).restart();
}

function setNodeStatus(id, status) {
    const n = topology.nodes.find(x => x.id === id);
    if (n) n.status = status;
}

// ============================================
// CONFIDENCE GAUGE (D3.js)
// ============================================
let gaugeArc = null;
const GC = {
    cx: 100, cy: 100, radius: 70,
    startAngle: -Math.PI * 0.75,
    endAngle: Math.PI * 0.75,
};

function initGauge() {
    const svg = d3.select('#confidence-gauge');
    if (!svg.node()) return;
    svg.selectAll('*').remove();

    const { cx, cy, radius, startAngle, endAngle } = GC;

    const defs = svg.append('defs');
    const gg = defs.append('linearGradient').attr('id', 'gg')
        .attr('x1', '0%').attr('y1', '0%').attr('x2', '100%').attr('y2', '0%');
    gg.append('stop').attr('offset', '0%').attr('stop-color', '#ef4444');
    gg.append('stop').attr('offset', '50%').attr('stop-color', '#f59e0b');
    gg.append('stop').attr('offset', '100%').attr('stop-color', '#10b981');

    const arc = d3.arc().innerRadius(radius - 6).outerRadius(radius + 6)
        .startAngle(startAngle).endAngle(endAngle).cornerRadius(6);

    svg.append('path').attr('d', arc()).attr('transform', `translate(${cx},${cy})`)
        .attr('fill', '#16162a').attr('stroke', 'rgba(255,255,255,0.03)').attr('stroke-width', 1);

    gaugeArc = svg.append('path').attr('transform', `translate(${cx},${cy})`)
        .attr('fill', 'url(#gg)').attr('opacity', 0.85);

    const ticks = [0, 25, 50, 75, 100];
    const tg = svg.append('g').attr('class', 'gauge-ticks');
    ticks.forEach(t => {
        const a = startAngle + (t / 100) * (endAngle - startAngle);
        const R = radius + 14;
        tg.append('text')
            .attr('x', cx + R * Math.cos(a - Math.PI / 2))
            .attr('y', cy + R * Math.sin(a - Math.PI / 2))
            .attr('text-anchor', 'middle').attr('dominant-baseline', 'middle')
            .text(`${t}`);
    });

    updateConfidenceGauge(0);
}

function updateConfidenceGauge(confidence) {
    if (!gaugeArc) return;
    const { cx, cy, radius, startAngle, endAngle } = GC;
    const val = Math.max(0, Math.min(1, confidence));
    const target = startAngle + val * (endAngle - startAngle);

    gaugeArc.transition().duration(1400).ease(d3.easeCubicOut)
        .attrTween('d', function () {
            const cur = this._end || startAngle;
            const interp = d3.interpolate(cur, target);
            this._end = target;
            return t => d3.arc().innerRadius(radius - 6).outerRadius(radius + 6)
                .startAngle(startAngle).endAngle(interp(t)).cornerRadius(6)();
        });

    const pct = Math.round(val * 100);
    const label = DOM['gauge-label'];
    const sub = DOM['gauge-sublabel'];

    if (label) {
        const cur = parseInt(label.textContent) || 0;
        animateNum(label, cur, pct, 1100);
        label.style.color = pct >= 80 ? '#10b981' : pct >= 50 ? '#f59e0b' : '#ef4444';
    }
    if (sub) {
        sub.textContent = pct >= 80 ? 'High confidence' : pct >= 50 ? 'Moderate confidence' : 'Low confidence — manual review';
    }

    Store.set('confidence', pct);
}

function animateNum(el, from, to, dur) {
    const t0 = performance.now();
    function step(ts) {
        const p = Math.min((ts - t0) / dur, 1);
        el.textContent = `${Math.round(from + (to - from) * d3.easeCubicOut(p))}%`;
        if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
}

// ============================================
// INITIALIZE
// ============================================
function init() {
    cacheDOM();

    // Visuals
    initParticles();
    initWaveform();
    initGraph();
    initGauge();

    // Network
    connectWS();
    fetchTokenStats();

    // Voice
    initSpeech();

    // Event listeners
    DOM['voice-btn'].addEventListener('click', toggleListening);
    DOM['send-btn'].addEventListener('click', processTextInput);
    DOM['text-input'].addEventListener('keydown', e => { if (e.key === 'Enter') processTextInput(); });

    document.querySelectorAll('.demo-btn').forEach(btn => {
        btn.addEventListener('click', () => triggerDemo(btn.dataset.scenario));
    });

    // Collapsible section toggles
    document.querySelectorAll('.collapsible-toggle').forEach(toggle => {
        toggle.addEventListener('click', () => {
            const targetId = toggle.getAttribute('data-target');
            const body = document.getElementById(targetId);
            const chevron = toggle.querySelector('.chevron');
            if (!body || !chevron) return;

            const isExpanded = body.classList.contains('expanded');
            if (isExpanded) {
                body.classList.remove('expanded');
                chevron.textContent = '\u25b8';
                chevron.classList.add('collapsed');
            } else {
                body.classList.add('expanded');
                chevron.textContent = '\u25be';
                chevron.classList.remove('collapsed');
            }
        });
    });

    DOM['approve-btn'].addEventListener('click', () => {
        const data = DOM['approval-modal']._data;
        if (data && ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'approve', command: data.command, incident_id: data.incident_id }));
            addTranscript('user', `✅ Approved: ${data.command}`);
        }
        hideApprovalModal();
    });

    DOM['reject-btn'].addEventListener('click', () => {
        const data = DOM['approval-modal']._data;
        addTranscript('user', `❌ Rejected: ${data?.command || 'command'}`);
        speak('Command rejected.');
        hideApprovalModal();
    });

    if (synthesis) synthesis.onvoiceschanged = () => synthesis.getVoices();
}

// Boot
document.addEventListener('DOMContentLoaded', init);
