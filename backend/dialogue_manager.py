import json
import logging
import os
import time

import requests
from dotenv import load_dotenv
from requests import exceptions as requests_exceptions
from requests.adapters import HTTPAdapter

load_dotenv()

logger = logging.getLogger("backend")

_mimo_session = requests.Session()
_mimo_adapter = HTTPAdapter(pool_connections=10, pool_maxsize=10, max_retries=0)
_mimo_session.mount("http://", _mimo_adapter)
_mimo_session.mount("https://", _mimo_adapter)


def _env_flag(name, default=False):
    raw = os.getenv(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def should_normalize_chat_text(purpose="input"):
    env_name = "MIMO_NORMALIZE_INPUT_ENABLED" if purpose == "input" else "MIMO_NORMALIZE_OUTPUT_ENABLED"
    return _env_flag(env_name, False)


def _get_generation_max_tokens(user_input):
    raw = os.getenv("MIMO_MAX_TOKENS")
    if raw is not None:
        try:
            return max(128, int(raw))
        except (TypeError, ValueError):
            pass
    text = user_input.strip() if isinstance(user_input, str) else ""
    if not text:
        return 256
    return max(256, min(800, len(text) * 4))


class ContextManager:
    def __init__(self):
        self.context = []
        self.max_rounds = 3

    def add_message(self, role, content):
        self.context.append({"role": role, "content": content})
        if len(self.context) > 2 * self.max_rounds:
            self.context = self.context[-2 * self.max_rounds :]

    def get_context(self):
        return list(self.context)

    def clear_context(self):
        self.context = []


context_managers = {}


def get_or_create_context(user_id):
    if user_id not in context_managers:
        context_managers[user_id] = ContextManager()
    return context_managers[user_id]


def _get_mimo_config():
    api_key = os.getenv("MIMO_API_KEY")
    api_url = os.getenv("MIMO_API_URL")
    model_id = os.getenv("MIMO_MODEL")
    timeout_seconds = float(os.getenv("MIMO_TIMEOUT_SECONDS", "15"))
    retries = int(os.getenv("MIMO_RETRIES", "2"))
    if not all([api_key, api_url, model_id]):
        raise RuntimeError("Missing mimo API configuration. Check backend/.env.")
    return {
        "api_key": api_key,
        "api_url": api_url,
        "model_id": model_id,
        "timeout_seconds": timeout_seconds,
        "retries": retries,
    }


def _build_headers(api_key):
    return {
        "Content-Type": "application/json",
        "api-key": api_key,
        "Accept": "application/json, text/event-stream",
    }


def _get_chat_messages(user_id, user_input):
    context_manager = get_or_create_context(user_id)
    messages = context_manager.get_context()
    messages.append({"role": "user", "content": user_input})
    if not messages or messages[0].get("role") != "system":
        messages.insert(
            0,
            {
                "role": "system",
                "content": "你是一个智能语音助手，请用简洁、自然、直接的中文回答用户问题。",
            },
        )
    return context_manager, messages


def _build_generation_payload(model_id, user_input, messages, stream=False):
    payload = {
        "model": model_id,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": _get_generation_max_tokens(user_input),
    }
    if stream:
        payload["stream"] = True
    return payload


def _coerce_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks = []
        for item in content:
            if isinstance(item, str):
                chunks.append(item)
                continue
            if not isinstance(item, dict):
                continue
            text_value = item.get("text")
            if isinstance(text_value, str):
                chunks.append(text_value)
                continue
            nested_text = item.get("content")
            if isinstance(nested_text, str):
                chunks.append(nested_text)
        return "".join(chunks)
    return ""


def _extract_choice_text(choice):
    if not isinstance(choice, dict):
        return ""
    delta = choice.get("delta")
    if isinstance(delta, dict):
        content = _coerce_content(delta.get("content"))
        if content:
            return content
    message = choice.get("message")
    if isinstance(message, dict):
        content = _coerce_content(message.get("content"))
        if content:
            return content
    return _coerce_content(choice.get("text"))


def _iter_sse_payloads(response):
    buffer = []
    for raw_line in response.iter_lines(decode_unicode=False):
        if raw_line is None:
            continue
        if isinstance(raw_line, bytes):
            line = raw_line.decode("utf-8", errors="replace").strip("\r")
        else:
            line = str(raw_line).strip("\r")
        if not line:
            if buffer:
                yield "\n".join(buffer)
                buffer = []
            continue
        if line.startswith(":"):
            continue
        if line.startswith("data:"):
            buffer.append(line[5:].lstrip())
    if buffer:
        yield "\n".join(buffer)


def _request_with_retry(api_url, headers, payload, timeout_seconds, retries, stream=False):
    last_error = None
    for attempt in range(retries + 1):
        try:
            response = _mimo_session.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=timeout_seconds,
                stream=stream,
            )
        except requests_exceptions.RequestException as exc:
            last_error = exc
            if attempt >= retries:
                raise
            time.sleep(0.5 * (attempt + 1))
            continue

        if response.status_code == 200:
            return response

        retryable_status = {408, 429, 500, 502, 503, 504}
        if response.status_code in retryable_status and attempt < retries:
            last_error = RuntimeError(
                f"mimo request failed: status={response.status_code}, body={response.text}"
            )
            response.close()
            time.sleep(0.5 * (attempt + 1))
            continue

        body = response.text
        response.close()
        raise RuntimeError(f"mimo request failed: status={response.status_code}, body={body}")

    if last_error:
        raise last_error
    raise RuntimeError("mimo request failed for unknown reason")


def generate_response(user_id, user_input):
    try:
        config = _get_mimo_config()
        context_manager, messages = _get_chat_messages(user_id, user_input)
        payload = _build_generation_payload(config["model_id"], user_input, messages, stream=False)
        response = _request_with_retry(
            config["api_url"],
            _build_headers(config["api_key"]),
            payload,
            config["timeout_seconds"],
            config["retries"],
            stream=False,
        )
        try:
            result = response.json()
        finally:
            response.close()

        choices = result.get("choices") or []
        if not choices:
            raise RuntimeError(f"mimo returned invalid payload: {result}")

        assistant_reply = _extract_choice_text(choices[0]).strip()
        if not assistant_reply:
            raise RuntimeError(f"mimo returned empty response: {result}")

        context_manager.add_message("user", user_input)
        context_manager.add_message("assistant", assistant_reply)
        return assistant_reply
    except Exception as exc:
        logger.error("mimo_generate_response_failed", extra={"user_id": user_id, "details": str(exc)})
        return "抱歉，我现在暂时无法提供回答，请稍后再试。"


def stream_generate_response(user_id, user_input):
    config = _get_mimo_config()
    context_manager, messages = _get_chat_messages(user_id, user_input)
    payload = _build_generation_payload(config["model_id"], user_input, messages, stream=True)
    response = _request_with_retry(
        config["api_url"],
        _build_headers(config["api_key"]),
        payload,
        config["timeout_seconds"],
        config["retries"],
        stream=True,
    )

    assistant_parts = []
    try:
        for event_payload in _iter_sse_payloads(response):
            payload_text = event_payload.strip()
            if not payload_text:
                continue
            if payload_text == "[DONE]":
                break

            try:
                event_data = json.loads(payload_text)
            except json.JSONDecodeError:
                logger.warning("mimo_stream_invalid_json", extra={"details": payload_text[:500]})
                continue

            if "error" in event_data:
                raise RuntimeError(str(event_data["error"]))

            choices = event_data.get("choices") or []
            chunk = "".join(_extract_choice_text(choice) for choice in choices)
            if chunk:
                assistant_parts.append(chunk)
                yield {"type": "delta", "delta": chunk}

        assistant_reply = "".join(assistant_parts).strip()
        if not assistant_reply:
            raise RuntimeError("mimo stream completed without assistant content")

        context_manager.add_message("user", user_input)
        context_manager.add_message("assistant", assistant_reply)
        yield {"type": "done", "assistant_reply": assistant_reply}
    finally:
        response.close()


def clear_user_context(user_id):
    if user_id in context_managers:
        context_managers[user_id].clear_context()


def normalize_chinese_text(text, purpose="input"):
    if not isinstance(text, str):
        return text
    original = text.strip()
    if not original:
        return original

    try:
        api_key = os.getenv("MIMO_API_KEY")
        api_url = os.getenv("MIMO_API_URL")
        model_id = os.getenv("MIMO_MODEL")
        timeout_seconds = float(
            os.getenv("MIMO_NORMALIZE_TIMEOUT_SECONDS", os.getenv("MIMO_TIMEOUT_SECONDS", "10"))
        )
        retries = int(os.getenv("MIMO_NORMALIZE_RETRIES", os.getenv("MIMO_RETRIES", "1")))
        if not all([api_key, api_url, model_id]):
            return original

        if purpose == "input":
            system_prompt = (
                "你是中文文本规范助手。下面是一段语音识别得到的原始文本，可能包含口语、错别字、"
                "缺少标点或表达不完整。请在不改变原意的前提下，将它整理成自然、准确、简体中文文本，"
                "只返回处理后的内容。"
            )
        else:
            system_prompt = (
                "你是中文文本规范助手。下面是一段即将展示给用户的回复，请在不改变原意的前提下，"
                "将它整理成自然、流畅、规范的简体中文书面表达，只返回处理后的内容。"
            )

        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": original},
            ],
            "temperature": 0.3,
            "max_tokens": max(128, len(original) * 2),
        }
        response = _request_with_retry(
            api_url,
            _build_headers(api_key),
            payload,
            timeout_seconds,
            retries,
            stream=False,
        )
        try:
            result = response.json()
        finally:
            response.close()

        choices = result.get("choices") or []
        if not choices:
            logger.warning("normalize_chinese_invalid_response", extra={"details": str(result)})
            return original

        content = _extract_choice_text(choices[0]).strip()
        return content or original
    except Exception as exc:
        logger.error("normalize_chinese_exception", extra={"details": str(exc)})
        return original
