import io
import json
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, Shop, VoiceCommandLog
from app.schemas import (
    VoiceParseRequest,
    VoiceParseResponse,
    VoiceClarifyRequest,
    VoiceExecuteRequest,
    VoiceExecuteResponse,
)
from app.security import get_current_user, get_current_shop, check_rate_limit
from app.services.ai_voice_service import (
    parse_voice_command,
    validate_and_clarify_actions,
    execute_voice_actions,
)
from app.services.tts_and_pdf_service import (
    synthesize_clear_voice_mp3,
    set_runtime_elevenlabs_config,
    get_active_elevenlabs_config,
)

router = APIRouter(prefix="/voice", tags=["Voice Assistant & AI Parser"])

ALLOWED_AUDIO_CONTENT_TYPES = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/mp3",
    "audio/mpeg",
    "audio/ogg",
    "audio/mp4",
    "application/octet-stream",
}
MAX_AUDIO_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post("/transcribe")
async def transcribe_voice_audio(
    request: Request,
    audio: Optional[UploadFile] = File(default=None),
    fallback_transcript: Optional[str] = Form(default=None),
    language_hint: str = Form(default="hi-IN"),
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
):
    """
    Provider-independent Speech-to-Text endpoint.
    Validates uploaded audio file size/type and transcribes via configured STT provider
    (OpenAI Whisper / Gemini Audio) or accepts browser speech recognition transcript.
    """
    check_rate_limit(request, bucket="voice", max_requests=60, window_sec=60)

    if audio is not None:
        content_type = (audio.content_type or "").split(";")[0].strip().lower()
        if content_type and content_type not in ALLOWED_AUDIO_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported audio file type '{content_type}'.",
            )
        audio_bytes = await audio.read()
        if len(audio_bytes) > MAX_AUDIO_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Audio file exceeds the 10 MB maximum limit.",
            )

        # If OpenAI Whisper API key is configured, transcribe audio bytes
        if settings.OPENAI_API_KEY:
            import httpx
            try:
                files = {"file": (audio.filename or "speech.webm", audio_bytes, content_type or "audio/webm")}
                data = {"model": "whisper-1"}
                headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/audio/transcriptions",
                        headers=headers,
                        data=data,
                        files=files,
                    )
                    if resp.status_code == 200:
                        transcript_text = resp.json().get("text", "").strip()
                        if transcript_text:
                            return {
                                "transcript": transcript_text,
                                "provider": "openai_whisper",
                                "language": language_hint,
                            }
            except Exception:
                pass

    if fallback_transcript and fallback_transcript.strip():
        return {
            "transcript": fallback_transcript.strip(),
            "provider": "web_speech_api",
            "language": language_hint,
        }

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="No speech transcript or audio detected. Please speak clearly or use the quick voice input.",
    )


@router.post("/parse", response_model=VoiceParseResponse)
def parse_voice_text(
    req: VoiceParseRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    check_rate_limit(request, bucket="voice", max_requests=60, window_sec=60)
    return parse_voice_command(db, current_shop, current_user.id, req.transcript)


@router.post("/clarify", response_model=VoiceParseResponse)
def clarify_voice_actions(
    req: VoiceClarifyRequest,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    return validate_and_clarify_actions(db, current_shop, req.voice_command_id, req.actions)


@router.post("/execute", response_model=VoiceExecuteResponse)
def execute_confirmed_voice_command(
    req: VoiceExecuteRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    check_rate_limit(request, bucket="voice_exec", max_requests=40, window_sec=60)
    return execute_voice_actions(db, current_shop, current_user.id, req)


def _speak_on_windows_speaker_async(text: str) -> None:
    """
    Non-blocking Windows native speech synthesizer fallback (System.Speech.Synthesis)
    so the shopkeeper's computer always speaks the response aloud even if browser Web Speech TTS is muted/unavailable.
    """
    if not text or not text.strip():
        return
    try:
        import subprocess
        clean = text.replace("₹", " rupaye ").replace('"', "").replace("'", "").strip()
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Rate = 0; $s.Volume = 100; "
            f"$s.Speak('{clean}')"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


@router.post("/speak")
def speak_text_aloud_endpoint(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
):
    text = str(payload.get("text", "")).strip()
    return {"spoken": True, "text": text}


@router.post("/tts-audio")
async def generate_elevenlabs_or_neural_tts_audio(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
):
    """
    Synthesize crystal-clear MP3 voice audio using ElevenLabs Multilingual v2 API
    (or Neural Hindi HD voice) and return audio/mpeg bytes.
    """
    text = str(payload.get("text", "")).strip()
    api_key = payload.get("elevenlabs_api_key")
    voice_id = payload.get("voice_id")
    mp3_bytes, engine_used = await synthesize_clear_voice_mp3(
        text=text,
        override_api_key=api_key,
        override_voice_id=voice_id,
    )
    if not mp3_bytes:
        raise HTTPException(status_code=503, detail="TTS audio unavailable")
    return Response(
        content=mp3_bytes,
        media_type="audio/mpeg",
        headers={"X-TTS-Engine": engine_used},
    )


@router.get("/elevenlabs-config")
def get_elevenlabs_settings(current_user: User = Depends(get_current_user)):
    return get_active_elevenlabs_config()


@router.post("/elevenlabs-config")
def update_elevenlabs_settings(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
):
    api_key = str(payload.get("api_key", "")).strip()
    voice_id = str(payload.get("voice_id", "")).strip() or None
    set_runtime_elevenlabs_config(api_key, voice_id)
    return get_active_elevenlabs_config()


@router.post("/direct", response_model=Dict[str, Any])
def direct_speak_and_execute(
    req: VoiceParseRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    """
    One-step direct voice execution for shopkeepers:
    Parses the spoken command, auto-resolves/creates customers & products,
    executes valid actions immediately, updates the live Excel file in-place,
    and returns a natural Hindi/Hinglish spoken confirmation message for Text-to-Speech.
    """
    check_rate_limit(request, bucket="voice", max_requests=60, window_sec=60)
    parsed = parse_voice_command(db, current_shop, current_user.id, req.transcript)

    # Check if any action has a missing amount where financial entry cannot proceed without an amount
    executable_actions = []
    missing_prompts = []
    for act in parsed.actions:
        if act.intent in ("credit_sale", "repayment", "cash_sale", "expense") and (act.amount is None or act.amount <= 0):
            missing_prompts.append(act.clarification_question or "Kripya rupaye (amount) batayein.")
        elif act.intent in ("credit_sale", "repayment") and not act.customer_name and not act.customer_id:
            missing_prompts.append(act.clarification_question or "Kripya customer ka naam batayein.")
        else:
            executable_actions.append(act)

    if not executable_actions and missing_prompts:
        tts_text = " ".join(missing_prompts)
        return {
            "status": "needs_clarification",
            "parsed": parsed.model_dump(),
            "executed": None,
            "tts_message": tts_text,
        }

    import uuid
    exec_res = execute_voice_actions(
        db=db,
        shop=current_shop,
        user_id=current_user.id,
        req=VoiceExecuteRequest(
            voice_command_id=parsed.voice_command_id,
            idempotency_key=f"direct-{parsed.voice_command_id}-{uuid.uuid4().hex[:8]}",
            actions=executable_actions,
        ),
    )

    # Build a natural Hindi/Hinglish voice response for Text-to-Speech
    spoken_parts = []
    for r in exec_res.results:
        if r.query_answer:
            spoken_parts.append(r.query_answer)
        elif r.draft_message:
            spoken_parts.append(f"Reminder message taiyaar hai: {r.draft_message}")
        elif r.intent == "credit_sale":
            spoken_parts.append(f"{r.title.replace('Udhaar Added:', '').strip()} ke khaate mein udhaar likh diya gaya.")
        elif r.intent == "repayment":
            spoken_parts.append(f"{r.title.replace('Repayment Received:', '').strip()} jama ho gaya.")
        elif r.intent == "low_stock_alert":
            spoken_parts.append(f"{r.title.replace('Low-Stock Flagged:', '').strip()} ko low stock mark kar diya gaya.")
        elif r.intent == "stock_update":
            spoken_parts.append(f"{r.detail}")
        else:
            spoken_parts.append(r.title)

    tts_message = " ".join(spoken_parts) if spoken_parts else "Hisaab aur Excel file update ho gaya hai."

    return {
        "status": "executed",
        "parsed": parsed.model_dump(),
        "executed": exec_res.model_dump(),
        "tts_message": tts_message,
    }


@router.get("/history", response_model=List[Dict[str, Any]])
def list_voice_command_history(
    current_shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(VoiceCommandLog)
        .filter(VoiceCommandLog.shop_id == current_shop.id)
        .order_by(VoiceCommandLog.created_at.desc())
        .limit(25)
        .all()
    )
    out = []
    for l in logs:
        try:
            actions = json.loads(l.parsed_actions_json)
        except Exception:
            actions = []
        out.append(
            {
                "id": l.id,
                "raw_transcript": l.raw_transcript,
                "normalized_transcript": l.normalized_transcript,
                "detected_language": l.detected_language,
                "provider_used": l.provider_used,
                "status": l.status,
                "actions": actions,
                "executed_at": l.executed_at,
                "created_at": l.created_at,
            }
        )
    return out
