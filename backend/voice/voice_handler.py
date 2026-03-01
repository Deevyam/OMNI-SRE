"""
Omni-SRE — Voice Handler
Processes voice commands via Mistral API for intent extraction.
Uses browser Web Speech API on frontend for STT/TTS (zero-latency, no extra API key).
"""
import json
from mistralai import Mistral
from backend.engine.prompts import SYSTEM_PROMPT_VOICE_INTENT


class VoiceHandler:
    def __init__(self, mistral_api_key: str = "", elevenlabs_api_key: str = ""):
        self.mistral_api_key = mistral_api_key
        self.elevenlabs_api_key = elevenlabs_api_key
        self.client = Mistral(api_key=mistral_api_key) if mistral_api_key else None

    async def process_text_command(self, text: str, conversation_history: list[dict] = None) -> dict:
        """
        Process a text command (from browser Web Speech API transcription).
        Extract intent using Mistral and route to the appropriate action.
        Accepts optional conversation_history to detect follow-up intents.
        """
        if not self.client:
            return {
                "intent": "chat",
                "response_text": "Voice processing unavailable — no API key configured.",
            }

        # Build context-aware prompt when conversation history exists
        context_hint = ""
        if conversation_history and len(conversation_history) > 0:
            recent = conversation_history[-5:]
            history_text = "\n".join(
                f"{'User' if m['role'] == 'user' else 'Agent'}: {m['content']}"
                for m in recent
            )
            context_hint = f"\n\nConversation context (there is an active incident being discussed):\n{history_text}\n"

        try:
            response = await self.client.chat.complete_async(
                model="mistral-large-latest",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_VOICE_INTENT},
                    {"role": "user", "content": f"Voice command: \"{text}\"{context_hint}"},
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
            )

            result = json.loads(response.choices[0].message.content)

            return {
                "intent": result.get("intent", "chat"),
                "service_name": result.get("service_name", ""),
                "logs": result.get("logs", ""),
                "command": result.get("command", ""),
                "context": result.get("context", ""),
                "response_text": result.get("response_text", "Command received."),
                "approved": result.get("approved", False),
                "raw_text": text,
            }

        except Exception as e:
            return {
                "intent": "chat",
                "response_text": f"I had trouble understanding that command: {str(e)}",
                "error": str(e),
                "raw_text": text,
            }

    async def process_audio(self, audio_base64: str) -> dict:
        """
        Process raw audio input. In production, this would use Voxtral-Mini-Realtime.
        For the hackathon demo, we use browser-side Web Speech API for STT,
        so this is a fallback for direct audio upload scenarios.
        """
        # For hackathon: audio transcription happens browser-side via Web Speech API
        # This endpoint exists for future Voxtral-Realtime integration
        return {
            "intent": "chat",
            "response_text": "Audio processing received. For the demo, please use the microphone button for real-time voice.",
            "note": "Browser Web Speech API handles STT. This endpoint is for Voxtral-Realtime integration.",
        }

    async def generate_speech_response(self, text: str) -> dict:
        """
        Generate TTS response. Uses browser Web Speech API (SpeechSynthesis)
        on the frontend for zero-latency speech. This method provides metadata.
        """
        return {
            "text": text,
            "method": "browser_tts",  # Frontend handles via SpeechSynthesis API
            "ssml": None,
        }
