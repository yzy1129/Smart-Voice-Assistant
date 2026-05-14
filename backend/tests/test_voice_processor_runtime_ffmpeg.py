import math
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import voice_processor as vp


class _FakeOpenAIWhisperModel:
    def transcribe(self, audio_file_path, **kwargs):
        return {
            "text": "test ok",
            "segments": [{"avg_logprob": -0.1}],
        }


class _FakeFasterWhisperSegment:
    def __init__(self, text="test ok", avg_logprob=-0.1):
        self.text = text
        self.avg_logprob = avg_logprob


class _FakeFasterWhisperModel:
    def transcribe(self, audio_file_path, **kwargs):
        return [_FakeFasterWhisperSegment()], object()


def _create_temp_wav(duration_seconds=0.5, sample_rate=16000):
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    frame_count = int(duration_seconds * sample_rate)
    silence_frame = (0).to_bytes(2, byteorder="little", signed=True)
    with wave.open(path, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(silence_frame * frame_count)
    return path


class VoiceProcessorRuntimeFfmpegTest(unittest.TestCase):
    def test_runtime_ffmpeg_probe_does_not_depend_on_stale_import_snapshot(self):
        tmp_path = _create_temp_wav(duration_seconds=0.25)
        try:
            with mock.patch.object(vp, "FFMPEG_AVAILABLE", False), \
                mock.patch.object(vp, "_get_ffmpeg_bin", return_value=r"D:\fake\ffmpeg.exe"), \
                mock.patch.object(vp, "setup_ffmpeg", return_value=False), \
                mock.patch.object(
                    vp,
                    "_get_whisper_model",
                    return_value={
                        "model": _FakeOpenAIWhisperModel(),
                        "engine": "openai-whisper",
                        "device_requested": "auto",
                        "device_used": "cpu",
                        "model_name": "fake",
                    },
                ):
                result = vp.recognize_speech(tmp_path, beam_size=5, device_pref="auto")

            self.assertEqual(result["text"], "test ok")
            self.assertEqual(result["confidence"], -0.1)
            self.assertEqual(result["engine"], "openai-whisper")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_faster_whisper_can_transcribe_wav_without_system_ffmpeg(self):
        tmp_path = _create_temp_wav(duration_seconds=0.5)
        try:
            with mock.patch.object(vp, "_get_ffmpeg_bin", return_value=None), \
                mock.patch.object(vp, "setup_ffmpeg", return_value=False), \
                mock.patch.object(
                    vp,
                    "_get_whisper_model",
                    return_value={
                        "model": _FakeFasterWhisperModel(),
                        "engine": "faster-whisper",
                        "device_requested": "auto",
                        "device_used": "cpu",
                        "model_name": "fake",
                    },
                ):
                result = vp.recognize_speech(tmp_path, beam_size=5, device_pref="auto")

            self.assertEqual(result["text"], "test ok")
            self.assertEqual(result["confidence"], -0.1)
            self.assertEqual(result["engine"], "faster-whisper")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_wave_duration_fallback_works_without_audiosegment_or_ffprobe(self):
        tmp_path = _create_temp_wav(duration_seconds=0.5)
        try:
            with mock.patch.object(vp, "AudioSegment", None), \
                mock.patch.object(vp, "_get_ffprobe_bin", return_value=None):
                duration = vp.get_audio_duration_seconds(tmp_path)

            self.assertIsNotNone(duration)
            self.assertTrue(math.isclose(duration, 0.5, rel_tol=0.0, abs_tol=0.02))
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
