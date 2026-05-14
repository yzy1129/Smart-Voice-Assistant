import os
import re
import subprocess
import sys
import requests
import json
import base64
import glob
from datetime import datetime
from dotenv import load_dotenv
import logging
import time
from functools import lru_cache
import shutil
import wave

import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'), override=True)
logger = logging.getLogger("backend.voice")
_CUDA_RUNTIME_BROKEN_REASON = None


def _prepend_to_path(paths):
    current_path = os.environ.get("PATH", "")
    existing = {part.strip().lower() for part in current_path.split(os.pathsep) if part.strip()}
    additions = []
    for raw in paths or []:
        candidate = os.path.normpath(str(raw or "").strip())
        if not candidate or not os.path.isdir(candidate):
            continue
        key = candidate.lower()
        if key in existing:
            continue
        existing.add(key)
        additions.append(candidate)
    if additions:
        os.environ["PATH"] = os.pathsep.join(additions + [current_path]) if current_path else os.pathsep.join(additions)
    return additions


def _discover_windows_cuda_runtime_dirs():
    if os.name != "nt":
        return []

    patterns = []
    cuda_path = os.getenv("CUDA_PATH")
    cudnn_path = os.getenv("CUDNN_PATH")
    if cuda_path:
        patterns.append(os.path.join(cuda_path, "bin"))
    if cudnn_path:
        patterns.append(os.path.join(cudnn_path, "bin"))
        patterns.append(os.path.join(cudnn_path, "bin", "*"))

    patterns.extend(
        [
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v*\bin",
            r"C:\Program Files\NVIDIA\CUDNN\v*\bin",
            r"C:\Program Files\NVIDIA\CUDNN\v*\bin\*",
        ]
    )

    target_files = {"cublas64_12.dll", "cudnn_ops64_9.dll", "cudnn64_9.dll", "nvcc.exe"}
    discovered = []
    seen = set()
    for pattern in patterns:
        for match in glob.glob(pattern):
            candidate = os.path.normpath(match)
            if not os.path.isdir(candidate):
                continue
            key = candidate.lower()
            if key in seen:
                continue
            seen.add(key)
            try:
                names = {entry.name.lower() for entry in os.scandir(candidate) if entry.is_file()}
            except OSError:
                continue
            if names.intersection(target_files):
                discovered.append(candidate)
    return discovered


def _setup_windows_cuda_runtime():
    added = _prepend_to_path(_discover_windows_cuda_runtime_dirs())
    if added:
        logger.info("windows_cuda_runtime_path_added", extra={"paths": added})
    return added


_setup_windows_cuda_runtime()


def _mark_cuda_runtime_broken(reason: str):
    global _CUDA_RUNTIME_BROKEN_REASON
    text = str(reason or "").strip()
    if text:
        _CUDA_RUNTIME_BROKEN_REASON = text
        try:
            _is_cuda_available.cache_clear()
        except Exception:
            pass


def _get_cuda_runtime_broken_reason():
    return _CUDA_RUNTIME_BROKEN_REASON

def _http_get_with_retry(url: str, timeout_seconds: float, retries: int):
    last_error = None
    for attempt in range(max(1, retries)):
        try:
            return requests.get(url, timeout=timeout_seconds)
        except Exception as e:
            last_error = e
            time.sleep(min(1.0, 0.2 * (attempt + 1)))
    raise last_error

# 尝试导入AudioSegment，如果失败则记录警告
AudioSegment = None
try:
    from pydub import AudioSegment
    # 设置pydub的ffmpeg路径
    ffmpeg_path = os.getenv('FFMPEG_PATH')
    if ffmpeg_path and os.path.exists(ffmpeg_path):
        AudioSegment.converter = ffmpeg_path
        AudioSegment.ffmpeg = ffmpeg_path
        AudioSegment.ffprobe = ffmpeg_path.replace('ffmpeg.exe', 'ffprobe.exe')
        # 同时设置环境变量，让Whisper也能找到ffmpeg
        os.environ['PATH'] = os.path.dirname(ffmpeg_path) + os.pathsep + os.environ['PATH']
except ImportError:
    logger.warning("pydub_not_installed")

# 简化的ffmpeg路径设置
def setup_ffmpeg():
    """从环境变量直接设置ffmpeg路径"""
    # 直接从环境变量获取
    ffmpeg_path = os.getenv('FFMPEG_PATH')
    logger.info("ffmpeg_path_loaded", extra={"ffmpeg_path": ffmpeg_path})
    
    if ffmpeg_path:
        # 确保路径中的反斜杠是正确的
        ffmpeg_path = os.path.normpath(ffmpeg_path)
        ffmpeg_dir = os.path.dirname(ffmpeg_path)
        
        # 检查路径是否存在
        if os.path.exists(ffmpeg_path):
            logger.info("ffmpeg_exists", extra={"ffmpeg_path": ffmpeg_path})
        else:
            logger.warning("ffmpeg_missing", extra={"ffmpeg_path": ffmpeg_path})
            return False
        
        # 将ffmpeg所在目录添加到PATH环境变量
        current_path = os.environ.get('PATH', '')
        if ffmpeg_dir not in current_path:
            os.environ['PATH'] = ffmpeg_dir + os.pathsep + current_path
            logger.info("ffmpeg_dir_added_to_path", extra={"ffmpeg_dir": ffmpeg_dir})
        
        # 同时设置pydub的路径（如果已导入）
        if AudioSegment:
            AudioSegment.converter = ffmpeg_path
            AudioSegment.ffmpeg = ffmpeg_path
            # 尝试设置ffprobe路径
            ffprobe_path = os.path.join(ffmpeg_dir, 'ffprobe.exe')
            if os.path.exists(ffprobe_path):
                AudioSegment.ffprobe = ffprobe_path
        
        # 验证ffmpeg是否真正可用
        ffmpeg_bin = ffmpeg_path if os.path.exists(ffmpeg_path) else shutil.which("ffmpeg")
        if ffmpeg_bin:
            try:
                # 测试ffmpeg命令
                result = subprocess.run([ffmpeg_bin, '-version'], 
                                      capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    logger.info("ffmpeg_available_and_working", extra={"ffmpeg_bin": ffmpeg_bin})
                    return True
                else:
                    logger.warning("ffmpeg_command_failed", extra={"return_code": result.returncode})
                    return False
            except subprocess.TimeoutExpired:
                logger.warning("ffmpeg_timeout")
                return False
            except Exception as e:
                logger.warning("ffmpeg_test_exception", extra={"details": str(e)})
                return False
        else:
            logger.warning("ffmpeg_unavailable")
            return False
    else:
        # 检查系统PATH中的ffmpeg
        system_ffmpeg = shutil.which("ffmpeg")
        if system_ffmpeg:
            logger.info("ffmpeg_found_in_system_path", extra={"ffmpeg_bin": system_ffmpeg})
            return True
        else:
            logger.warning("ffmpeg_path_not_set_and_not_in_system_path")
            return False

# 在模块加载时尝试设置ffmpeg
FFMPEG_AVAILABLE = setup_ffmpeg()

# 确保uploads和audios目录存在
base_dir = BASE_DIR
uploads_dir = os.path.join(base_dir, 'uploads')
audios_dir = os.path.join(base_dir, 'audios')
os.makedirs(uploads_dir, exist_ok=True)
os.makedirs(audios_dir, exist_ok=True)

@lru_cache(maxsize=1)
def _get_whisper_model():
    model_name = os.getenv('WHISPER_MODEL', 'base')
    try:
        device_pref = (os.getenv("WHISPER_DEVICE") or "auto").strip().lower()
        device = "cpu"
        cuda_available = False
        try:
            import torch
            cuda_available = bool(torch.cuda.is_available())
        except Exception:
            cuda_available = False
        
        if device_pref in {"auto", ""}:
            device = "cuda" if cuda_available else "cpu"
        elif device_pref in {"cuda", "gpu"}:
            device = "cuda" if cuda_available else "cpu"
        else:
            device = "cpu"

        logger.info(
            "whisper_model_loading",
            extra={
                "model_name": model_name,
                "device": device,
                "cuda_available": cuda_available,
                "engine": "faster-whisper"
            },
        )
        
        # 优先使用 faster-whisper
        from faster_whisper import WhisperModel, download_model
        compute_type = "float16" if device == "cuda" else "int8"
        print(f"[Whisper] 正在加载模型: {model_name}")
        print(f"[Whisper] 引擎: faster-whisper, 设备: {device}, 精度: {compute_type}")
        
        # 显式下载模型以显示进度
        try:
            print(f"[Whisper] 检查模型缓存...")
            sys.stdout.flush()
            
            # 映射模型名称到 HuggingFace 完整路径
            hf_model_name = model_name
            if model_name == 'large-v3':
                hf_model_name = 'Systran/faster-whisper-large-v3'
            elif model_name == 'medium':
                hf_model_name = 'Systran/faster-whisper-medium'
            elif model_name == 'small':
                hf_model_name = 'Systran/faster-whisper-small'
            elif model_name == 'base':
                hf_model_name = 'Systran/faster-whisper-base'
            elif model_name == 'tiny':
                hf_model_name = 'Systran/faster-whisper-tiny'
                
            # 设置 HF 镜像（如果需要）
            if not os.getenv('HF_ENDPOINT'):
                os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
                print(f"[Whisper] 已自动切换到 HuggingFace 镜像源: https://hf-mirror.com")

            # 使用 download_model 显式下载，它会调用 huggingface_hub 并显示 tqdm 进度条
            model_path = download_model(hf_model_name)
            print(f"[Whisper] 模型就绪: {model_path}")
        except Exception as dl_error:
            print(f"[Whisper] 模型下载/检查失败: {dl_error}")
            print(f"[Whisper] 请检查网络连接，或尝试手动下载模型到 HuggingFace 缓存目录")
            raise dl_error

        # 加载模型
        model = WhisperModel(model_path, device=device, compute_type=compute_type)
        print(f"[Whisper] 模型加载成功！")
        return model

    except ImportError:
        print("[Whisper] 未检测到 faster-whisper，回退到 openai-whisper 引擎")
        logger.warning("faster_whisper_not_installed_fallback_to_openai_whisper")
        # 回退到 openai-whisper
        import whisper
        return whisper.load_model(model_name, device=device)
    except Exception as e:
        logger.error("whisper_model_load_failed", extra={"model_name": model_name, "details": str(e)})
        raise

def _get_model_name():
    return (os.getenv('WHISPER_MODEL', 'base') or 'base').strip()


@lru_cache(maxsize=1)
def _get_torch_cuda_status():
    status = {
        "available": False,
        "built": False,
        "device_count": 0,
        "version": None,
    }
    try:
        import torch

        is_built = False
        try:
            is_built = bool(torch.backends.cuda.is_built())
        except Exception:
            is_built = False

        is_available = bool(torch.cuda.is_available())
        device_count = int(torch.cuda.device_count()) if is_available else 0
        status.update(
            {
                "available": is_available,
                "built": is_built,
                "device_count": device_count,
                "version": getattr(torch.version, "cuda", None),
            }
        )
    except Exception:
        pass
    return status


@lru_cache(maxsize=1)
def _get_ctranslate2_cuda_status():
    status = {
        "available": False,
        "device_count": 0,
        "version": None,
    }
    try:
        import ctranslate2

        device_count = int(ctranslate2.get_cuda_device_count())
        status.update(
            {
                "available": device_count > 0,
                "device_count": device_count,
                "version": getattr(ctranslate2, "__version__", None),
            }
        )
    except Exception:
        pass
    return status


@lru_cache(maxsize=1)
def _has_faster_whisper():
    try:
        import faster_whisper  # noqa: F401

        return True
    except Exception:
        return False


@lru_cache(maxsize=1)
def _has_openai_whisper():
    try:
        import whisper  # noqa: F401

        return True
    except Exception:
        return False


@lru_cache(maxsize=1)
def _get_available_asr_engine():
    if _has_faster_whisper():
        return "faster-whisper"
    if _has_openai_whisper():
        return "openai-whisper"

    return "unavailable"


def get_asr_runtime_status(device_pref=None):
    requested = _normalize_whisper_device(device_pref)
    engine = _get_available_asr_engine()
    torch_status = _get_torch_cuda_status()
    ctranslate2_status = _get_ctranslate2_cuda_status()
    cuda_runtime_broken_reason = _get_cuda_runtime_broken_reason()

    if engine == "faster-whisper":
        cuda_available = bool(ctranslate2_status["available"]) and not cuda_runtime_broken_reason
        compute_type = "float16" if cuda_available else "int8"
        cuda_backend = "ctranslate2"
    elif engine == "openai-whisper":
        cuda_available = bool(torch_status["available"]) and not cuda_runtime_broken_reason
        compute_type = "float16" if cuda_available else "float32"
        cuda_backend = "torch"
    else:
        cuda_available = False
        compute_type = None
        cuda_backend = None

    if requested in {"auto", "cuda"}:
        resolved = "cuda" if cuda_available else "cpu"
    else:
        resolved = "cpu"

    return {
        "engine": engine,
        "model_name": _get_model_name(),
        "device_requested": requested,
        "device_used": resolved,
        "cuda_available": cuda_available,
        "cuda_backend": cuda_backend,
        "compute_type": compute_type,
        "faster_whisper_installed": _has_faster_whisper(),
        "openai_whisper_installed": _has_openai_whisper(),
        "ctranslate2_cuda_available": bool(ctranslate2_status["available"]),
        "ctranslate2_cuda_device_count": int(ctranslate2_status["device_count"]),
        "ctranslate2_version": ctranslate2_status["version"],
        "torch_cuda_available": bool(torch_status["available"]),
        "torch_cuda_built": bool(torch_status["built"]),
        "torch_cuda_device_count": int(torch_status["device_count"]),
        "torch_cuda_version": torch_status["version"],
        "cuda_runtime_broken": bool(cuda_runtime_broken_reason),
        "cuda_runtime_error": cuda_runtime_broken_reason,
    }


@lru_cache(maxsize=1)
def _is_cuda_available():
    return bool(get_asr_runtime_status().get("cuda_available"))


def _normalize_whisper_device(device_pref=None):
    raw = device_pref if device_pref is not None else os.getenv("WHISPER_DEVICE", "auto")
    normalized = str(raw or "auto").strip().lower()
    if normalized in {"", "auto"}:
        return "auto"
    if normalized in {"cuda", "gpu"}:
        return "cuda"
    return "cpu"


def _resolve_whisper_device(device_pref=None):
    requested = _normalize_whisper_device(device_pref)
    cuda_available = _is_cuda_available()
    if requested == "cuda":
        resolved = "cuda" if cuda_available else "cpu"
    elif requested == "auto":
        resolved = "cuda" if cuda_available else "cpu"
    else:
        resolved = "cpu"
    return requested, resolved, cuda_available


def _map_hf_model_name(model_name):
    mapping = {
        'large-v3': 'Systran/faster-whisper-large-v3',
        'medium': 'Systran/faster-whisper-medium',
        'small': 'Systran/faster-whisper-small',
        'base': 'Systran/faster-whisper-base',
        'tiny': 'Systran/faster-whisper-tiny',
    }
    return mapping.get(model_name, model_name)


@lru_cache(maxsize=4)
def _download_faster_whisper_model(model_name):
    from faster_whisper import download_model

    if not os.getenv('HF_ENDPOINT'):
        os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
        print("[Whisper] 已自动切换到 HuggingFace 镜像源: https://hf-mirror.com")

    print("[Whisper] 检查模型缓存...")
    sys.stdout.flush()
    model_path = download_model(_map_hf_model_name(model_name))
    print(f"[Whisper] 模型就绪: {model_path}")
    return model_path


@lru_cache(maxsize=8)
def _load_faster_whisper_model(model_name, device):
    from faster_whisper import WhisperModel

    compute_type = "float16" if device == "cuda" else "int8"
    logger.info(
        "whisper_model_loading",
        extra={
            "model_name": model_name,
            "device": device,
            "cuda_available": _is_cuda_available(),
            "engine": "faster-whisper",
            "compute_type": compute_type,
        },
    )
    print(f"[Whisper] 正在加载模型: {model_name}")
    print(f"[Whisper] 引擎: faster-whisper, 设备: {device}, 精度: {compute_type}")
    model_path = _download_faster_whisper_model(model_name)
    model = WhisperModel(model_path, device=device, compute_type=compute_type)
    print("[Whisper] 模型加载成功")
    return model


@lru_cache(maxsize=8)
def _load_openai_whisper_model(model_name, device):
    import whisper

    logger.warning(
        "faster_whisper_not_installed_fallback_to_openai_whisper",
        extra={"model_name": model_name, "device": device},
    )
    print("[Whisper] 未检测到 faster-whisper，回退到 openai-whisper")
    print(f"[Whisper] 引擎: openai-whisper, 设备: {device}")
    return whisper.load_model(model_name, device=device)


def _get_whisper_model(device_pref=None):
    model_name = _get_model_name()
    requested, resolved, cuda_available = _resolve_whisper_device(device_pref)
    try:
        model = _load_faster_whisper_model(model_name, resolved)
        return {
            "model": model,
            "engine": "faster-whisper",
            "model_name": model_name,
            "device_requested": requested,
            "device_used": resolved,
            "cuda_available": cuda_available,
            "compute_type": "float16" if resolved == "cuda" else "int8",
        }
    except ImportError:
        model = _load_openai_whisper_model(model_name, resolved)
        return {
            "model": model,
            "engine": "openai-whisper",
            "model_name": model_name,
            "device_requested": requested,
            "device_used": resolved,
            "cuda_available": cuda_available,
            "compute_type": "float16" if resolved == "cuda" else "float32",
        }
    except Exception as e:
        logger.error(
            "whisper_model_load_failed",
            extra={
                "model_name": model_name,
                "device_requested": requested,
                "device_used": resolved,
                "details": str(e),
            },
        )
        raise


def _warmup_whisper_model(model_info):
    engine = str(model_info.get("engine") or "").strip().lower()
    device_used = str(model_info.get("device_used") or "").strip().lower()
    model = model_info.get("model")
    if device_used != "cuda" or model is None:
        return

    dummy_audio = np.zeros(16000, dtype=np.float32)
    if engine == "faster-whisper":
        segments, _ = model.transcribe(
            dummy_audio,
            language=os.getenv("ASR_LANGUAGE", "zh").strip() or "zh",
            beam_size=1,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt="",
            word_timestamps=False,
            vad_filter=False,
        )
        list(segments)
        return

    if engine == "openai-whisper":
        model.transcribe(dummy_audio, language=os.getenv("ASR_LANGUAGE", "zh").strip() or "zh", fp16=True)


def preload_model(device_pref=None):
    """预加载 Whisper 模型，避免首次请求延迟。"""
    model_name = _get_model_name()
    requested, resolved, _ = _resolve_whisper_device(device_pref)
    logger.info(
        "whisper_model_preloading",
        extra={"model_name": model_name, "device_requested": requested, "device_used": resolved},
    )
    try:
        model_info = _get_whisper_model(device_pref=device_pref)
        _warmup_whisper_model(model_info)
        logger.info(
            "whisper_model_preloaded",
            extra={"model_name": model_name, "device_used": model_info.get("device_used") or resolved},
        )
        return True
    except Exception as e:
        error_msg = str(e)
        error_lower = error_msg.lower()
        gpu_error_tokens = ("cuda", "gpu", "cublas", "cudnn", "cudart", "ctranslate2")
        if resolved == "cuda" and any(token in error_lower for token in gpu_error_tokens):
            _mark_cuda_runtime_broken(error_msg)
            logger.warning(
                "whisper_model_preload_gpu_failed_fallback_to_cpu",
                extra={"model_name": model_name, "details": error_msg},
            )
            try:
                model_info = _get_whisper_model(device_pref="cpu")
                logger.info("whisper_model_preloaded", extra={"model_name": model_name, "device_used": "cpu"})
                return True
            except Exception as cpu_error:
                logger.error("whisper_model_preload_cpu_fallback_failed", extra={"details": str(cpu_error)})
                return False
        logger.error("whisper_model_preload_failed", extra={"details": str(e)})
        return False


def _get_ffprobe_bin():
    ffmpeg_path = os.getenv('FFMPEG_PATH')
    if ffmpeg_path:
        ffmpeg_path = os.path.normpath(ffmpeg_path)
        ffmpeg_dir = os.path.dirname(ffmpeg_path)
        ffprobe_path = os.path.join(ffmpeg_dir, 'ffprobe.exe')
        if os.path.exists(ffprobe_path):
            return ffprobe_path
    return shutil.which("ffprobe")

def _get_ffmpeg_bin():
    ffmpeg_path = os.getenv('FFMPEG_PATH')
    if ffmpeg_path:
        ffmpeg_path = os.path.normpath(ffmpeg_path)
        if os.path.exists(ffmpeg_path):
            return ffmpeg_path
    return shutil.which("ffmpeg")


def _is_ffmpeg_available():
    """Runtime ffmpeg probe.

    Avoid relying on the module import-time `FFMPEG_AVAILABLE` snapshot because
    the backend process can stay alive while PATH/FFMPEG_PATH changes later.
    """
    ffmpeg_bin = _get_ffmpeg_bin()
    if ffmpeg_bin:
        return True
    try:
        return bool(setup_ffmpeg())
    except Exception:
        return False


def _is_wave_file(audio_file_path: str):
    return str(audio_file_path or "").lower().endswith(".wav")


def _get_wave_duration_seconds(audio_file_path: str):
    if not _is_wave_file(audio_file_path) or not os.path.exists(audio_file_path):
        return None
    try:
        with wave.open(audio_file_path, "rb") as wav_file:
            frame_count = wav_file.getnframes()
            sample_rate = wav_file.getframerate()
            if sample_rate <= 0:
                return None
            return float(frame_count) / float(sample_rate)
    except Exception as e:
        logger.warning("wave_duration_read_failed", extra={"details": str(e)})
        return None


def _get_wave_volume_stats(audio_file_path: str):
    if not _is_wave_file(audio_file_path) or not os.path.exists(audio_file_path):
        return None
    try:
        with wave.open(audio_file_path, "rb") as wav_file:
            sample_width = wav_file.getsampwidth()
            channels = max(1, int(wav_file.getnchannels()))
            frame_bytes = wav_file.readframes(wav_file.getnframes())

        if not frame_bytes:
            return {"available": False}

        if sample_width == 1:
            samples = np.frombuffer(frame_bytes, dtype=np.uint8).astype(np.float32)
            samples = (samples - 128.0) / 128.0
        elif sample_width == 2:
            samples = np.frombuffer(frame_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        elif sample_width == 4:
            samples = np.frombuffer(frame_bytes, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            return {"available": False, "unsupported_sample_width": sample_width}

        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        if samples.size == 0:
            return {"available": False}

        peak = float(np.max(np.abs(samples)))
        rms = float(np.sqrt(np.mean(np.square(samples))))
        mean_db = 20 * np.log10(max(rms, 1e-6))
        max_db = 20 * np.log10(max(peak, 1e-6))
        level = None
        if mean_db <= -35:
            level = "low"
        elif mean_db <= -20:
            level = "medium"
        else:
            level = "high"
        return {
            "available": True,
            "mean_db": round(float(mean_db), 2),
            "max_db": round(float(max_db), 2),
            "level": level,
            "source": "wave",
        }
    except Exception as e:
        logger.warning("wave_volume_detect_failed", extra={"details": str(e)})
        return {"available": False}


def _resample_audio(samples: np.ndarray, source_rate: int, target_rate: int):
    if not isinstance(samples, np.ndarray):
        return samples
    if source_rate <= 0 or target_rate <= 0 or source_rate == target_rate or samples.size == 0:
        return samples.astype(np.float32, copy=False)
    target_length = max(1, round(samples.shape[0] * float(target_rate) / float(source_rate)))
    source_positions = np.linspace(0.0, 1.0, num=samples.shape[0], endpoint=False)
    target_positions = np.linspace(0.0, 1.0, num=target_length, endpoint=False)
    return np.interp(target_positions, source_positions, samples).astype(np.float32)


def _normalize_waveform_for_asr(samples: np.ndarray):
    if not isinstance(samples, np.ndarray) or samples.size == 0:
        return samples

    normalized = samples.astype(np.float32, copy=True)
    mean_value = float(np.mean(normalized))
    if np.isfinite(mean_value) and abs(mean_value) >= 1e-4:
        normalized = normalized - mean_value

    peak = float(np.max(np.abs(normalized))) if normalized.size else 0.0
    rms = float(np.sqrt(np.mean(np.square(normalized)))) if normalized.size else 0.0
    if not np.isfinite(peak) or not np.isfinite(rms) or peak < 1e-4 or rms < 1e-5:
        return normalized.astype(np.float32, copy=False)

    try:
        target_peak = float(os.getenv("ASR_TARGET_PEAK", "0.75"))
    except Exception:
        target_peak = 0.75
    try:
        target_rms = float(os.getenv("ASR_TARGET_RMS", "0.16"))
    except Exception:
        target_rms = 0.16
    try:
        max_gain = float(os.getenv("ASR_MAX_GAIN", "10.0"))
    except Exception:
        max_gain = 10.0

    gain = min(target_peak / peak, target_rms / rms, max_gain)
    if not np.isfinite(gain) or gain <= 1.02:
        return normalized.astype(np.float32, copy=False)

    normalized = np.clip(normalized * gain, -1.0, 1.0)
    return normalized.astype(np.float32, copy=False)


def _load_wave_audio_for_asr(audio_file_path: str, target_sample_rate: int = 16000):
    if not _is_wave_file(audio_file_path) or not os.path.exists(audio_file_path):
        return None
    try:
        with wave.open(audio_file_path, "rb") as wav_file:
            sample_width = wav_file.getsampwidth()
            channels = max(1, int(wav_file.getnchannels()))
            sample_rate = int(wav_file.getframerate())
            frame_bytes = wav_file.readframes(wav_file.getnframes())

        if not frame_bytes:
            return None

        if sample_width == 1:
            samples = np.frombuffer(frame_bytes, dtype=np.uint8).astype(np.float32)
            samples = (samples - 128.0) / 128.0
        elif sample_width == 2:
            samples = np.frombuffer(frame_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        elif sample_width == 4:
            samples = np.frombuffer(frame_bytes, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            return None

        if channels > 1:
            samples = samples.reshape(-1, channels).mean(axis=1)
        if sample_rate > 0 and target_sample_rate > 0 and sample_rate != target_sample_rate:
            samples = _resample_audio(samples, sample_rate, target_sample_rate)
        samples = _normalize_waveform_for_asr(samples)
        return samples.astype(np.float32, copy=False)
    except Exception as e:
        logger.warning("wave_audio_load_failed", extra={"details": str(e)})
        return None


def _engine_requires_ffmpeg_binary(engine_name: str):
    return str(engine_name or "").strip().lower() == "openai-whisper"

def get_audio_volume_stats(audio_file_path: str):
    enabled = os.getenv("AUDIO_DIAGNOSTICS_ENABLED", "1").strip().lower() in {"1", "true", "yes", "on"}
    if not enabled:
        return {"available": False, "disabled": True}
    wave_stats = _get_wave_volume_stats(audio_file_path)
    if wave_stats is not None and wave_stats.get("available"):
        return wave_stats
    ffmpeg_bin = _get_ffmpeg_bin()
    if not ffmpeg_bin:
        return {"available": False}
    if not audio_file_path or not os.path.exists(audio_file_path):
        return {"available": False}
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "info",
        "-i",
        audio_file_path,
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        raw = (result.stderr or "") + "\n" + (result.stdout or "")
        mean_match = re.search(r"mean_volume:\s*([-0-9.]+)\s*dB", raw)
        max_match = re.search(r"max_volume:\s*([-0-9.]+)\s*dB", raw)
        mean_db = float(mean_match.group(1)) if mean_match else None
        max_db = float(max_match.group(1)) if max_match else None
        level = None
        if isinstance(mean_db, (int, float)):
            if mean_db <= -35:
                level = "low"
            elif mean_db <= -20:
                level = "medium"
            else:
                level = "high"
        return {"available": True, "mean_db": mean_db, "max_db": max_db, "level": level}
    except Exception as e:
        logger.warning("audio_volume_detect_failed", extra={"details": str(e)})
        return {"available": False}

def get_audio_duration_seconds(audio_file_path):
    wave_duration = _get_wave_duration_seconds(audio_file_path)
    if wave_duration is not None:
        return wave_duration
    if not AudioSegment:
        ffprobe_bin = _get_ffprobe_bin()
        if not ffprobe_bin:
            return None
        try:
            result = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_file_path],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode != 0:
                logger.warning("ffprobe_duration_failed", extra={"details": result.stderr.strip()})
                return None
            duration_raw = (result.stdout or "").strip()
            if not duration_raw:
                return None
            return float(duration_raw)
        except Exception as e:
            logger.warning("ffprobe_duration_exception", extra={"details": str(e)})
            return None
    try:
        audio = AudioSegment.from_file(audio_file_path)
        return float(len(audio)) / 1000.0
    except Exception as e:
        logger.warning("audio_duration_read_failed", extra={"details": str(e)})
        ffprobe_bin = _get_ffprobe_bin()
        if not ffprobe_bin:
            return None
        try:
            result = subprocess.run(
                [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_file_path],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode != 0:
                logger.warning("ffprobe_duration_failed", extra={"details": result.stderr.strip()})
                return None
            duration_raw = (result.stdout or "").strip()
            if not duration_raw:
                return None
            return float(duration_raw)
        except Exception as e2:
            logger.warning("ffprobe_duration_exception", extra={"details": str(e2)})
            return None

def _sanitize_output_tag(output_tag):
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(output_tag or "asr")).strip("_")
    return cleaned or "asr"


def _get_asr_filter_chain(profile="configured"):
    normalized = str(profile or "configured").strip().lower()
    if normalized == "safe":
        return os.getenv(
            "ASR_SAFE_FFMPEG_FILTER",
            "highpass=f=55,lowpass=f=7800,dynaudnorm=f=120:g=21",
        )
    if normalized == "raw":
        return ""
    return os.getenv(
        "ASR_FFMPEG_FILTER",
        "highpass=f=80,lowpass=f=8000,dynaudnorm=f=150:g=15,silenceremove=start_periods=1:start_duration=0.10:start_threshold=-55dB:stop_periods=1:stop_duration=0.30:stop_threshold=-55dB",
    )


def prepare_audio_for_asr(input_path: str, profile="configured", filters=None, output_tag=None):
    ffmpeg_bin = _get_ffmpeg_bin()
    if not ffmpeg_bin:
        original_duration = get_audio_duration_seconds(input_path)
        return input_path, {
            "prepared": False,
            "original_duration_seconds": original_duration,
            "prepared_duration_seconds": original_duration,
            "trimmed": False,
            "trimmed_seconds": 0.0,
            "profile": profile,
        }
    if not os.path.exists(input_path):
        return input_path, {"prepared": False}
    original_duration = get_audio_duration_seconds(input_path)
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    resolved_tag = _sanitize_output_tag(output_tag or f"asr_{profile}")
    output_path = os.path.join(uploads_dir, f"{base_name}_{resolved_tag}.wav")
    if filters is None:
        filters = _get_asr_filter_chain(profile)
    base_cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        input_path,
        "-vn",
        "-ac",
        "1",
        "-ar",
        os.getenv("ASR_SAMPLE_RATE", "16000"),
        "-c:a",
        "pcm_s16le",
    ]
    cmd = base_cmd[:]
    if isinstance(filters, str) and filters.strip():
        cmd.extend(["-af", filters.strip()])
    cmd.append(output_path)
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            dur = get_audio_duration_seconds(output_path)
            trimmed_seconds = None
            trimmed = None
            if isinstance(original_duration, (int, float)) and isinstance(dur, (int, float)):
                delta = max(0.0, float(original_duration) - float(dur))
                trimmed_seconds = delta
                trimmed = delta >= 0.3
                return output_path, {
                    "prepared": True,
                    "original_duration_seconds": original_duration,
                    "prepared_duration_seconds": dur,
                    "trimmed": trimmed,
                    "trimmed_seconds": trimmed_seconds,
                    "profile": profile,
                }
    except Exception as e:
        logger.warning("asr_prepare_failed", extra={"details": str(e)})
    cmd2 = base_cmd + [output_path]
    try:
        subprocess.run(cmd2, capture_output=True, text=True, timeout=30, check=True)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            dur = get_audio_duration_seconds(output_path)
            trimmed_seconds = None
            trimmed = None
            if isinstance(original_duration, (int, float)) and isinstance(dur, (int, float)):
                delta = max(0.0, float(original_duration) - float(dur))
                trimmed_seconds = delta
                trimmed = delta >= 0.3
                return output_path, {
                    "prepared": True,
                    "original_duration_seconds": original_duration,
                    "prepared_duration_seconds": dur,
                    "trimmed": trimmed,
                    "trimmed_seconds": trimmed_seconds,
                    "profile": profile,
                }
    except Exception as e:
        logger.warning("asr_prepare_failed_fallback", extra={"details": str(e)})
    try:
        if os.path.exists(output_path):
            os.remove(output_path)
    except Exception:
        pass
    return input_path, {
        "prepared": False,
        "original_duration_seconds": original_duration,
        "prepared_duration_seconds": original_duration,
        "trimmed": False,
        "trimmed_seconds": 0.0,
        "profile": profile,
    }

def recognize_speech(audio_file_path, beam_size=None, device_pref=None, vad_filter=None, _allow_cpu_fallback=True):
    """使用Whisper模型进行语音识别，增加错误处理和备用方案"""
    try:
        # 首先检查文件是否存在
        if not os.path.exists(audio_file_path):
            logger.warning("audio_file_not_found", extra={"audio_file_path": audio_file_path})
            return {
                'text': "[无法识别语音] 音频文件不存在，请重试",
                'confidence': 0.0
            }
        
        # 检查文件大小
        file_size = os.path.getsize(audio_file_path)
        if file_size == 0:
            logger.warning("audio_file_empty", extra={"audio_file_path": audio_file_path})
            return {
                'text': "[无法识别语音] 音频文件为空",
                'confidence': 0.0
            }
        
        # 检查文件格式
        file_extension = os.path.splitext(audio_file_path)[1].lower()
        supported_formats = {'.wav', '.mp3', '.m4a', '.aac', '.ogg', '.webm', '.flac', '.opus'}
        if file_extension not in supported_formats:
            logger.warning("unsupported_audio_format", extra={
                "audio_file_path": audio_file_path, 
                "extension": file_extension
            })
            return {
                'text': f"[无法识别语音] 不支持的音频格式: {file_extension}",
                'confidence': 0.0
            }
        
        try:
            model_info = _get_whisper_model(device_pref=device_pref)
            target_sample_rate = int(os.getenv("ASR_SAMPLE_RATE", "16000"))
            audio_input = audio_file_path
            if file_extension == ".wav":
                waveform = _load_wave_audio_for_asr(audio_file_path, target_sample_rate=target_sample_rate)
                if waveform is not None and getattr(waveform, "size", 0) > 0:
                    audio_input = waveform
            if (
                _engine_requires_ffmpeg_binary(model_info.get("engine"))
                and isinstance(audio_input, str)
                and not _is_ffmpeg_available()
            ):
                logger.warning(
                    "ffmpeg_unavailable_for_asr",
                    extra={
                        "audio_file_path": audio_file_path,
                        "engine": model_info.get("engine"),
                    },
                )
                return {
                    'text': "[无法识别语音] 缺少ffmpeg，无法处理当前识别引擎所需的音频输入。请安装ffmpeg并配置FFMPEG_PATH后重试",
                    'confidence': 0.0,
                    'engine': model_info.get('engine'),
                    'device_requested': model_info.get('device_requested'),
                    'device_used': model_info.get('device_used'),
                }
            model = model_info["model"]
            if beam_size is None:
                beam_size = int(os.getenv('WHISPER_BEAM_SIZE', '1'))
            best_of = int(os.getenv('WHISPER_BEST_OF', '1'))
            if beam_size < 1:
                beam_size = 1
            if best_of < 1:
                best_of = 1
            language = os.getenv("ASR_LANGUAGE", "zh").strip() or "zh"
            condition_on_previous_text = os.getenv("ASR_CONDITION_ON_PREVIOUS_TEXT", "0").strip().lower() in {"1", "true", "yes", "on"}
            temperature_raw = os.getenv("ASR_TEMPERATURE", "0.0").strip()
            try:
                if "," in temperature_raw:
                    parts = [p.strip() for p in temperature_raw.split(",") if p.strip()]
                    values = tuple(float(p) for p in parts)
                    temperature = values if values else 0.0
                else:
                    temperature = float(temperature_raw)
            except Exception:
                temperature = 0.0
            initial_prompt = os.getenv("ASR_INITIAL_PROMPT") or "以下是普通话中文内容，尽量添加正确的标点符号。"
            no_speech_threshold = os.getenv("ASR_NO_SPEECH_THRESHOLD")
            logprob_threshold = os.getenv("ASR_LOGPROB_THRESHOLD")
            compression_ratio_threshold = os.getenv("ASR_COMPRESSION_RATIO_THRESHOLD")
            vad_filter_enabled = vad_filter
            if vad_filter_enabled is None:
                vad_filter_enabled = os.getenv("ASR_VAD_FILTER", "1").strip().lower() in {"1", "true", "yes", "on"}
            try:
                vad_min_silence_ms = int(os.getenv("ASR_VAD_MIN_SILENCE_MS", "500"))
            except Exception:
                vad_min_silence_ms = 500
            # 优先以已解析的引擎标识判定，避免依赖底层类型名细节。
            if model_info.get("engine") == "faster-whisper":
                # faster-whisper 的参数名略有不同
                transcribe_kwargs = {
                    "language": language,
                    "beam_size": beam_size,
                    "best_of": best_of,
                    "temperature": temperature,
                    "condition_on_previous_text": condition_on_previous_text,
                    "initial_prompt": initial_prompt,
                    "word_timestamps": False,
                    "vad_filter": bool(vad_filter_enabled),
                }
                if vad_filter_enabled:
                    transcribe_kwargs["vad_parameters"] = dict(min_silence_duration_ms=max(120, vad_min_silence_ms))
                segments, info = model.transcribe(audio_input, **transcribe_kwargs)
                segments = list(segments)
                text_result = "".join([segment.text for segment in segments]).strip()
                if not text_result:
                    text_result = '[无法识别语音] 未检测到有效语音内容'
                
                # 计算置信度
                if segments:
                    scores = [segment.avg_logprob for segment in segments]
                    confidence = sum(scores) / len(scores) if scores else 0
                else:
                    confidence = 0
                
                result = {
                    'text': text_result,
                    'confidence': confidence,
                    'engine': model_info.get('engine'),
                    'device_requested': model_info.get('device_requested'),
                    'device_used': model_info.get('device_used'),
                    'model_name': model_info.get('model_name'),
                }
            else:
                # openai-whisper 逻辑
                kwargs = {
                    "language": language,
                    "task": "transcribe",
                    "temperature": temperature,
                    "beam_size": beam_size,
                    "best_of": best_of,
                    "condition_on_previous_text": condition_on_previous_text,
                }
                try:
                    import torch

                    kwargs["fp16"] = bool(torch.cuda.is_available())
                except Exception:
                    pass
                if isinstance(initial_prompt, str) and initial_prompt.strip():
                    kwargs["initial_prompt"] = initial_prompt.strip()
                try:
                    if no_speech_threshold is not None and str(no_speech_threshold).strip():
                        kwargs["no_speech_threshold"] = float(str(no_speech_threshold).strip())
                except Exception:
                    pass
                try:
                    if logprob_threshold is not None and str(logprob_threshold).strip():
                        kwargs["logprob_threshold"] = float(str(logprob_threshold).strip())
                except Exception:
                    pass
                try:
                    if compression_ratio_threshold is not None and str(compression_ratio_threshold).strip():
                        kwargs["compression_ratio_threshold"] = float(str(compression_ratio_threshold).strip())
                except Exception:
                    pass
                transcribe_result = model.transcribe(
                    audio_input,
                    **kwargs,
                )
                
                # 返回识别结果和置信度
                text_result = transcribe_result.get('text', '[无法识别语音]').strip()
                if not text_result:
                    text_result = '[无法识别语音] 未检测到有效语音内容'
                
                segments = transcribe_result.get('segments') or []
                if segments:
                    scores = []
                    for seg in segments:
                        val = seg.get("avg_logprob")
                        if isinstance(val, (int, float)):
                            scores.append(float(val))
                    confidence = sum(scores) / len(scores) if scores else 0
                else:
                    confidence = 0
                
                result = {
                    'text': text_result,
                    'confidence': confidence,
                    'engine': model_info.get('engine'),
                    'device_requested': model_info.get('device_requested'),
                    'device_used': model_info.get('device_used'),
                    'model_name': model_info.get('model_name'),
                }
            
            logger.info("asr_success", extra={
                "audio_file_path": audio_file_path,
                "text_length": len(result['text']),
                "confidence": result['confidence'],
                "engine": result.get('engine'),
                "device_requested": result.get('device_requested'),
                "device_used": result.get('device_used'),
            })
            
            return result
        except RuntimeError as re:
            # 捕获运行时错误，通常是ffmpeg相关问题
            error_msg = str(re)
            error_lower = error_msg.lower()
            logger.warning("asr_runtime_error", extra={"details": error_msg})
            gpu_error_tokens = ("cuda", "gpu", "cublas", "cudnn", "cudart", "ctranslate2")
            ffmpeg_missing = (
                "系统找不到指定的文件" in error_msg
                or (
                    "not found" in error_lower
                    and any(token in error_lower for token in ("ffmpeg", "ffprobe"))
                )
            )
            if any(token in error_lower for token in gpu_error_tokens) and _allow_cpu_fallback:
                _mark_cuda_runtime_broken(error_msg)
                logger.warning(
                    "gpu_error_falling_back_to_cpu",
                    extra={"device_pref": device_pref, "audio_file_path": audio_file_path},
                )
                try:
                    return recognize_speech(
                        audio_file_path,
                        beam_size=beam_size,
                        device_pref='cpu',
                        _allow_cpu_fallback=False,
                    )
                except Exception as cpu_error:
                    logger.error("cpu_fallback_failed", extra={"details": str(cpu_error)})
                    return {
                        'text': "[无法识别语音] GPU 和 CPU 模式均失败，请检查系统配置",
                        'confidence': 0.0,
                        'device_requested': _normalize_whisper_device(device_pref),
                        'device_used': 'cpu',
                    }
            if ffmpeg_missing:
                return {
                    'text': "[无法识别语音] 找不到ffmpeg可执行文件，请安装并配置FFMPEG_PATH后重试",
                    'confidence': 0.0
                }
            return {
                'text': "[无法识别语音] 音频处理出错，请检查ffmpeg安装与配置",
                'confidence': 0.0
            }
        except ImportError:
            logger.warning("whisper_not_installed")
            return {
                'text': "[无法识别语音] 语音识别组件未安装，请联系管理员安装后重试",
                'confidence': 0.0
            }
        except Exception as e:
            # 捕获其他所有异常
            logger.error("asr_failed", extra={"details": str(e)})
            return {
                'text': "[无法识别语音] 识别失败，请改用文字输入或稍后重试",
                'confidence': 0.0
            }
    except Exception as outer_e:
        # 最后的异常捕获保障
        logger.error("asr_outer_failed", extra={"details": str(outer_e)})
        return {
            'text': "[无法识别语音] 系统错误，请使用文字输入",
            'confidence': 0.0
        }

def get_baidu_token():
    """获取百度API的访问令牌"""
    try:
        # 从环境变量获取百度API的配置信息
        app_id = os.getenv('BAIDU_APP_ID')
        api_key = os.getenv('BAIDU_API_KEY')
        secret_key = os.getenv('BAIDU_SECRET_KEY')
        
        if not all([app_id, api_key, secret_key]):
            raise Exception("百度API配置不完整，请检查.env文件")
        
        # 百度API的token获取URL
        url = f"https://aip.baidubce.com/oauth/2.0/token?grant_type=client_credentials&client_id={api_key}&client_secret={secret_key}"
        
        # 发送请求获取token
        timeout_seconds = float(os.getenv("HTTP_TIMEOUT_SECONDS", "12"))
        retries = int(os.getenv("HTTP_RETRIES", "3"))
        response = _http_get_with_retry(url, timeout_seconds=timeout_seconds, retries=retries)
        
        if response.status_code == 200:
            result = response.json()
            if 'access_token' in result:
                return result['access_token']
            else:
                raise Exception(f"百度API返回结果中缺少access_token: {result}")
        else:
            raise Exception(f"获取百度API令牌失败，状态码: {response.status_code}，响应: {response.text}")
    except Exception as e:
        logger.error("get_baidu_token_failed", extra={"details": str(e)})
        raise Exception(f"获取百度API令牌失败: {str(e)}")

def synthesize_speech(text, voice_id='female', speed=1.0, volume=1.0):
    """使用百度语音合成API将文本转换为语音
    
    Args:
        text: 要合成的文本
        voice_id: 语音类型，'female'为女声，'male'为男声
        speed: 语速，范围0.5-2.0，默认为1.0
        volume: 音量，范围0-1，默认为1.0
    
    Returns:
        生成的音频文件名
    """
    try:
        # 获取百度API的访问令牌
        token = get_baidu_token()
        
        # 转换参数到百度API所需的格式
        # per: 发音人选择，0为女声，1为男声
        per = 0 if voice_id == 'female' else 1
        
        # spd: 语速，百度API范围0-9，需要将0.5-2.0映射到0-9
        # 公式：spd = int((speed - 0.5) * 6) + 3
        spd = max(0, min(9, int((speed - 0.5) * 6) + 3))
        
        # vol: 音量，百度API范围0-15，需要将0-1映射到0-15
        vol = max(0, min(15, int(volume * 15)))
        
        logger.info("tts_params_mapped", extra={"per": per, "spd": spd, "vol": vol})
        
        # 百度语音合成API的URL，包含语音设置参数
        url = f"https://tsn.baidu.com/text2audio?tok={token}&tex={requests.utils.quote(text)}&cuid=python&lan=zh&ctp=1&per={per}&spd={spd}&vol={vol}"
        
        # 发送请求
        timeout_seconds = float(os.getenv("HTTP_TIMEOUT_SECONDS", "12"))
        retries = int(os.getenv("HTTP_RETRIES", "3"))
        response = _http_get_with_retry(url, timeout_seconds=timeout_seconds, retries=retries)
        
        if response.status_code == 200:
            # 检查响应是否为音频文件（不是JSON错误信息）
            content_type = response.headers.get('Content-Type', '')
            if 'audio/' in content_type:
                # 生成唯一的文件名
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S%f')
                audio_file_name = f"speech_{timestamp}.mp3"
                audio_file_path = os.path.join(audios_dir, audio_file_name)
                
                # 保存音频文件
                with open(audio_file_path, 'wb') as f:
                    f.write(response.content)
                
                # 返回音频文件的相对路径
                return audio_file_name
            else:
                # 处理JSON格式的错误响应
                try:
                    error_info = response.json()
                    logger.warning("tts_failed_json", extra={"details": error_info})
                    raise Exception(f"语音合成失败: {error_info}")
                except json.JSONDecodeError:
                    # 如果响应不是有效的JSON，直接使用响应内容
                    logger.warning("tts_failed_text", extra={"details": response.text})
                    raise Exception(f"语音合成失败: {response.text}")
        else:
            logger.warning("tts_failed_status", extra={"status_code": response.status_code})
            raise Exception(f"语音合成失败，状态码: {response.status_code}")
    except Exception as e:
        logger.error("tts_failed", extra={"details": str(e)})
        raise Exception(f"语音合成失败: {str(e)}")

def convert_audio_format(input_path, output_format='wav'):
    """转换音频格式"""
    try:
        # 检查是否有AudioSegment
        if not AudioSegment:
            # 如果没有AudioSegment，直接使用输入文件（如果格式匹配）
            if input_path.lower().endswith(f'.{output_format.lower()}'):
                return input_path
            else:
                # 尝试直接重命名文件，这不是真正的格式转换，但可以作为临时解决方案
                base_name = os.path.splitext(os.path.basename(input_path))[0]
                output_path = os.path.join(uploads_dir, f"{base_name}.{output_format}")
                try:
                    import shutil
                    shutil.copy2(input_path, output_path)
                    logger.warning("audio_format_fallback_copy")
                    return output_path
                except Exception as copy_error:
                    logger.warning("audio_format_copy_failed", extra={"details": str(copy_error)})
                    # 如果复制失败，直接返回原文件路径
                    return input_path
        
        # 加载音频文件
        audio = AudioSegment.from_file(input_path)
        
        # 生成输出文件路径
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        output_path = os.path.join(uploads_dir, f"{base_name}.{output_format}")
        
        # 导出为指定格式
        audio.export(output_path, format=output_format)
        
        return output_path
    except Exception as e:
        logger.warning("audio_format_convert_failed", extra={"details": str(e)})
        # 转换失败时返回原文件路径作为回退
        return input_path
