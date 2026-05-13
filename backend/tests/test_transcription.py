import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.models.transcript import Transcript, TranscriptSegment


def _make_seg(start, end, text):
    seg = MagicMock()
    seg.start = start
    seg.end = end
    seg.text = text
    return seg


@pytest.mark.asyncio
async def test_transcribe_audio_returns_segments(tmp_path, mock_redis):
    audio_file = tmp_path / "test.mp3"
    audio_file.write_bytes(b"\xff\xfb" + b"\x00" * 100)

    mock_response = MagicMock()
    mock_response.segments = [
        _make_seg(0.0, 3.0, "Hello world"),
        _make_seg(3.0, 6.0, "Goodbye world"),
    ]
    mock_response.text = "Hello world Goodbye world"
    mock_response.language = "en"

    with patch("groq.AsyncGroq") as mock_groq_cls:
        mock_client = AsyncMock()
        mock_groq_cls.return_value = mock_client
        mock_client.audio.transcriptions.create = AsyncMock(return_value=mock_response)

        from app.services.transcription import WhisperTranscriptionService
        svc = WhisperTranscriptionService()
        transcript = await svc.transcribe_audio(str(audio_file), "doc1", mock_redis)

    assert isinstance(transcript, Transcript)
    assert len(transcript.segments) == 2
    assert transcript.segments[0].text == "Hello world"
    assert transcript.segments[0].start == 0.0


@pytest.mark.asyncio
async def test_extract_audio_from_video_calls_ffmpeg(tmp_path):
    video_file = tmp_path / "test.mp4"
    video_file.write_bytes(b"\x00" * 100)

    mock_proc = AsyncMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(b"", b""))

    with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
        from app.services.transcription import WhisperTranscriptionService
        with patch("groq.AsyncGroq"):
            svc = WhisperTranscriptionService()
        output = await svc.extract_audio_from_video(str(video_file))

    assert mock_exec.called
    args = mock_exec.call_args[0]
    assert "ffmpeg" in args
    assert "-i" in args
    assert output.endswith(".wav")


@pytest.mark.asyncio
async def test_transcript_cached_in_redis(tmp_path, mock_redis):
    audio_file = tmp_path / "test.mp3"
    audio_file.write_bytes(b"\xff\xfb" + b"\x00" * 100)

    mock_response = MagicMock()
    mock_response.segments = [_make_seg(0.0, 2.0, "Cached text")]
    mock_response.text = "Cached text"
    mock_response.language = "en"

    with patch("groq.AsyncGroq") as mock_groq_cls:
        mock_client = AsyncMock()
        mock_groq_cls.return_value = mock_client
        mock_client.audio.transcriptions.create = AsyncMock(return_value=mock_response)

        from app.services.transcription import WhisperTranscriptionService
        svc = WhisperTranscriptionService()
        await svc.transcribe_audio(str(audio_file), "doc_cached", mock_redis)

        # Second call — should use cache, not call API again
        mock_client.audio.transcriptions.create.reset_mock()
        transcript2 = await svc.transcribe_audio(str(audio_file), "doc_cached", mock_redis)

    mock_client.audio.transcriptions.create.assert_not_called()
    assert transcript2.segments[0].text == "Cached text"


@pytest.mark.asyncio
async def test_transcription_error_handling(tmp_path):
    video_file = tmp_path / "bad.mp4"
    video_file.write_bytes(b"\x00" * 10)

    mock_proc = AsyncMock()
    mock_proc.returncode = 1
    mock_proc.communicate = AsyncMock(return_value=(b"", b"ffmpeg: error"))

    with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
        from app.services.transcription import WhisperTranscriptionService
        with patch("groq.AsyncGroq"):
            svc = WhisperTranscriptionService()
        with pytest.raises(RuntimeError, match="ffmpeg failed"):
            await svc.extract_audio_from_video(str(video_file))
