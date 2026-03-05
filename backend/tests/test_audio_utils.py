"""
Chordy - Audio Utilities Tests
"""

import os
import pytest
import tempfile
import numpy as np

from services.audio_utils import AudioUtils


class TestAudioValidation:
    """Test audio file validation."""

    def test_validate_supported_extensions(self):
        """Test that supported extensions are recognized."""
        supported = AudioUtils.SUPPORTED_FORMATS
        assert ".wav" in supported
        assert ".mp3" in supported
        assert ".m4a" in supported
        assert ".webm" in supported
        assert ".flac" in supported

    def test_validate_nonexistent_file(self):
        """Test validation of non-existent file."""
        with pytest.raises(FileNotFoundError):
            AudioUtils.validate_file("/nonexistent/file.wav")

    def test_validate_unsupported_format(self):
        """Test validation of unsupported format."""
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
            f.write(b"fake data")
            f.flush()
            try:
                with pytest.raises(ValueError, match="Unsupported"):
                    AudioUtils.validate_file(f.name)
            finally:
                os.unlink(f.name)


class TestAudioChunking:
    """Test audio chunking logic."""

    def test_chunk_short_audio(self):
        """Test chunking audio shorter than chunk duration."""
        sample_rate = 16000
        audio = np.random.randn(sample_rate * 3).astype(np.float32)  # 3 seconds

        chunks = AudioUtils.chunk_audio(audio, sample_rate, chunk_duration=5.0)
        assert len(chunks) == 1
        assert chunks[0]["start"] == 0.0

    def test_chunk_long_audio(self):
        """Test chunking longer audio."""
        sample_rate = 16000
        audio = np.random.randn(sample_rate * 30).astype(np.float32)  # 30 seconds

        chunks = AudioUtils.chunk_audio(audio, sample_rate, chunk_duration=5.0, overlap=0.5)
        assert len(chunks) > 1

        # Check chunks have proper timestamps
        for chunk in chunks:
            assert chunk["end"] > chunk["start"]
            assert "audio" in chunk

    def test_chunk_very_short_audio(self):
        """Test chunking audio shorter than 1 second is skipped."""
        sample_rate = 16000
        audio = np.random.randn(int(sample_rate * 0.5)).astype(np.float32)  # 0.5s

        chunks = AudioUtils.chunk_audio(audio, sample_rate, chunk_duration=5.0)
        assert len(chunks) == 0  # Too short


class TestSaveUpload:
    """Test file upload saving."""

    def test_save_upload(self):
        """Test saving uploaded file content."""
        import tempfile

        # Use temp dir as upload dir
        with tempfile.TemporaryDirectory() as tmpdir:
            os.environ["UPLOAD_DIR"] = tmpdir

            content = b"fake audio content"
            from unittest.mock import patch

            with patch("services.audio_utils.settings") as mock_settings:
                mock_settings.upload_dir = tmpdir
                mock_settings.max_upload_size_bytes = 1000000

                path = AudioUtils.save_upload(content, "test_audio.wav")
                assert os.path.exists(path)
                with open(path, "rb") as f:
                    assert f.read() == content
