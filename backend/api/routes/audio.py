"""
Chordy - Audio Upload & Processing API Routes
"""

import logging
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile, HTTPException, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from config import get_settings
from db.session import get_db
from models.database import Conversation, Segment, AnalysisResult
from models.schemas import (
    ConversationResponse,
    MessageResponse,
    SpeakerSegment,
)
from services.audio_utils import AudioUtils
from services.pipeline import Pipeline

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter()


async def _process_audio_background(
    conversation_id: str,
    audio_path: str,
    language: Optional[str],
    num_speakers: Optional[int],
    skip_speaker_id: bool,
    skip_analysis: bool,
):
    """
    Background task — processes audio through the full pipeline.
    Updates conversation status in the database as it progresses.
    """
    from db.session import async_session_factory

    async with async_session_factory() as db:
        try:
            # Mark as transcribing
            await db.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id)
                .values(status="transcribing")
            )
            await db.commit()

            # Run the full pipeline (CPU-bound)
            result = Pipeline.run_full_pipeline(
                audio_path=audio_path,
                language=language,
                num_speakers=num_speakers,
                skip_speaker_id=skip_speaker_id,
                skip_analysis=skip_analysis,
            )

            transcription = result.get("transcription", {})
            speaker_segments = result.get("speaker_segments", [])

            # Update conversation with transcription metadata
            await db.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id)
                .values(
                    status="analyzing" if not skip_analysis else "completed",
                    duration=transcription.get("duration", 0),
                    language=transcription.get("language", "en"),
                    speakers_count=result.get("speakers_detected", 0),
                )
            )
            await db.commit()

            # Store transcript segments
            for seg_data in speaker_segments:
                segment = Segment(
                    conversation_id=conversation_id,
                    speaker_label=seg_data.get("speaker_label", "Unknown"),
                    start_time=seg_data.get("start", 0),
                    end_time=seg_data.get("end", 0),
                    text=seg_data.get("text", ""),
                    confidence=seg_data.get("confidence"),
                )
                db.add(segment)
            await db.commit()

            # Store LLM analysis results
            analysis = result.get("analysis")
            if analysis and isinstance(analysis, dict) and "error" not in analysis:
                analysis_record = AnalysisResult(
                    conversation_id=conversation_id,
                    summary=analysis.get("summary"),
                    topics=analysis.get("topics"),
                    intents=analysis.get("intents"),
                    emotions=analysis.get("emotions"),
                    pain_points=analysis.get("pain_points"),
                    action_items=analysis.get("action_items"),
                    speaker_stats=analysis.get("speaker_stats"),
                    model_used=analysis.get("model_used"),
                    processing_time_sec=analysis.get("processing_time_sec"),
                )
                db.add(analysis_record)
                await db.commit()

            # Mark as completed
            await db.execute(
                update(Conversation)
                .where(Conversation.id == conversation_id)
                .values(status="completed")
            )
            await db.commit()

            logger.info(f"✅ Background processing complete: {conversation_id}")

        except Exception as e:
            logger.error(f"❌ Background processing failed for {conversation_id}: {e}", exc_info=True)
            try:
                await db.execute(
                    update(Conversation)
                    .where(Conversation.id == conversation_id)
                    .values(status="failed", error_message=str(e)[:1000])
                )
                await db.commit()
            except Exception:
                pass


@router.post(
    "/conversations/upload",
    response_model=ConversationResponse,
    status_code=201,
    summary="Upload audio file and begin processing",
)
async def upload_audio(
    background_tasks: BackgroundTasks,
    audio: UploadFile = File(..., description="Audio file: WAV, MP3, M4A, FLAC, OGG, WebM"),
    title: Optional[str] = Form(None, description="Conversation title (optional)"),
    language: Optional[str] = Form(None, description="Language code e.g. 'en'. Leave blank to auto-detect"),
    num_speakers: Optional[int] = Form(None, description="Expected speaker count. Leave blank to auto-detect"),
    skip_speaker_id: bool = Form(True, description="Skip speaker ID step (currently disabled — default True)"),
    skip_analysis: bool = Form(False, description="Skip LLM analysis step"),
    db: AsyncSession = Depends(get_db),
):
    """
    Upload an audio file. Processing runs in the background.

    **Steps (async):**
    1. File is saved immediately → returns conversation record with `status=uploaded`
    2. Background: Whisper transcription
    3. Background: Speaker identification (ECAPA-TDNN + KMeans)
    4. Background: LLM analysis (Ollama)

    Poll `GET /api/conversations/{id}` to track status:
    `uploaded → transcribing → analyzing → completed`
    """
    if not audio.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(audio.filename).suffix.lower()
    if ext not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format '{ext}'. Allowed: {', '.join(settings.allowed_extensions_list)}",
        )

    # Read & validate size
    file_content = await audio.read()
    if len(file_content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(file_content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(file_content)/1024/1024:.1f}MB). Max: {settings.max_upload_size_mb}MB",
        )

    # Save file to uploads/
    file_path = AudioUtils.save_upload(file_content, audio.filename)

    # Create DB record
    conversation = Conversation(
        title=title or Path(audio.filename).stem,
        audio_file_path=file_path,
        audio_file_name=audio.filename,
        status="uploaded",
    )
    db.add(conversation)
    await db.flush()
    await db.commit()
    await db.refresh(conversation)

    logger.info(f"📁 Uploaded: {audio.filename} → conversation {conversation.id}")

    # Kick off background processing
    background_tasks.add_task(
        _process_audio_background,
        conversation_id=conversation.id,
        audio_path=file_path,
        language=language,
        num_speakers=num_speakers,
        skip_speaker_id=skip_speaker_id,
        skip_analysis=skip_analysis,
    )

    return ConversationResponse.model_validate(conversation)


@router.post(
    "/conversations/upload-sync",
    response_model=dict,
    summary="Upload and process synchronously (best for testing)",
)
async def upload_audio_sync(
    audio: UploadFile = File(...),
    title: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
    num_speakers: Optional[int] = Form(None),
    skip_speaker_id: bool = Form(True, description="Default True for quick testing"),
    skip_analysis: bool = Form(True, description="Default True for quick testing"),
    db: AsyncSession = Depends(get_db),
):
    """
    Synchronous upload — waits for processing and returns everything at once.

    **Defaults:** `skip_speaker_id=true`, `skip_analysis=true` for fastest response.
    Set them to `false` to enable full pipeline (requires Whisper + Ollama running).
    """
    if not audio.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(audio.filename).suffix.lower()
    if ext not in settings.allowed_extensions_list:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {ext}")

    file_content = await audio.read()
    if len(file_content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    file_path = AudioUtils.save_upload(file_content, audio.filename)

    try:
        result = Pipeline.run_full_pipeline(
            audio_path=file_path,
            language=language,
            num_speakers=num_speakers,
            skip_speaker_id=skip_speaker_id,
            skip_analysis=skip_analysis,
        )

        transcription = result.get("transcription", {})
        conversation = Conversation(
            title=title or Path(audio.filename).stem,
            audio_file_path=file_path,
            audio_file_name=audio.filename,
            status="completed",
            duration=transcription.get("duration", 0),
            language=transcription.get("language", "en"),
            speakers_count=result.get("speakers_detected", 0),
        )
        db.add(conversation)
        await db.flush()

        for seg_data in result.get("speaker_segments", []):
            db.add(Segment(
                conversation_id=conversation.id,
                speaker_label=seg_data.get("speaker_label", "Unknown"),
                start_time=seg_data.get("start", 0),
                end_time=seg_data.get("end", 0),
                text=seg_data.get("text", ""),
                confidence=seg_data.get("confidence"),
            ))

        analysis = result.get("analysis")
        if analysis and isinstance(analysis, dict) and "error" not in analysis:
            db.add(AnalysisResult(
                conversation_id=conversation.id,
                summary=analysis.get("summary"),
                topics=analysis.get("topics"),
                intents=analysis.get("intents"),
                emotions=analysis.get("emotions"),
                pain_points=analysis.get("pain_points"),
                action_items=analysis.get("action_items"),
                speaker_stats=analysis.get("speaker_stats"),
                model_used=analysis.get("model_used"),
                processing_time_sec=analysis.get("processing_time_sec"),
            ))

        await db.commit()
        await db.refresh(conversation)

        result["conversation_id"] = conversation.id
        result["status"] = "completed"
        return result

    except Exception as e:
        logger.error(f"Sync processing failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
