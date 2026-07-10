"""Irtiqaa Video Tutor Agent — AdaL SDK primary, Gemini fallback."""

import json, os, time
from pathlib import Path
from adal_agent_sdk import AdalAgentOptions, query
from app.config import settings
from install_adal import ensure_installed  # NEW: auto-bootstrap the AdaL CLI binary

ENABLED_DEFAULT_TOOLS: list[str] = []  # no Web/Bash/Edit — answers ONLY from transcript in context
MODEL = "google-gemini-3-flash-preview"
_PROMPT_FILE = Path(__file__).parent.parent / "prompts" / "video_tutor_agent.md"
PROMPT_FILE = str(_PROMPT_FILE.resolve())
EVENTS_LOG = Path("events.jsonl")

MAX_HISTORY_TURNS = 5
MAX_TRANSCRIPT_CHARS = 12_000

# NEW: make sure ADAL_RUNTIME_PATH is set the moment this module is imported.
if not os.environ.get("ADAL_RUNTIME_PATH"):
    _resolved_runtime = ensure_installed()
    if _resolved_runtime:
        os.environ["ADAL_RUNTIME_PATH"] = _resolved_runtime
        print(f"[AdaL] runtime resolved at: {_resolved_runtime}")
    else:
        print("[AdaL] WARNING: could not auto-install runtime — will fall back to Gemini every call.")


def make_options() -> AdalAgentOptions:
    runtime_path = os.environ.get("ADAL_RUNTIME_PATH")
    try:
        return AdalAgentOptions(
            workspace=".",
            prompt_file=PROMPT_FILE,
            permission_mode="yolo",
            model=MODEL,
            enabled_default_tools=ENABLED_DEFAULT_TOOLS,
            runtime_path=runtime_path,
        )
    except TypeError:
        return AdalAgentOptions(
            workspace=".",
            prompt_file=PROMPT_FILE,
            permission_mode="yolo",
            model=MODEL,
            allowed_tools=ENABLED_DEFAULT_TOOLS,
            runtime_path=runtime_path,
        )


def log_event(event: dict, label: str) -> None:
    try:
        with EVENTS_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "turn": label, "event": event}) + "\n")
    except Exception as e:
        print(f"Failed to log event: {e}")


def _build_turn_prompt(question: str, transcript: str, history: list[dict]) -> str:
    transcript = transcript[:MAX_TRANSCRIPT_CHARS]
    history_block = ""
    if history:
        recent = history[-MAX_HISTORY_TURNS:]
        lines = [f"Q: {h['question']}\nA: {h['answer']}" for h in recent]
        history_block = "## Recent conversation\n" + "\n\n".join(lines) + "\n\n"
    return f"## Video transcript\n{transcript}\n\n{history_block}## New question\n{question}"


async def _ask_adal(question: str, transcript: str, history: list[dict], label: str) -> str:
    opts = make_options()
    prompt = _build_turn_prompt(question, transcript, history)
    chunks: list[str] = []
    async for event in query(prompt=prompt, options=opts):
        log_event(event, label)
        etype = event.get("type")
        if etype == "assistant.delta":
            chunks.append(event.get("text", ""))
        elif etype == "command.failed":
            raise RuntimeError(f"AdaL agent failed: {event.get('error', 'unknown error')}")
    answer = "".join(chunks).strip()
    if not answer:
        raise RuntimeError("AdaL agent returned an empty response")
    return answer


def _ask_gemini(question: str, transcript: str, history: list[dict]) -> str:
    import google.generativeai as genai
    genai.configure(api_key=settings.GEMINI_API_KEY)
    system_prompt = Path(PROMPT_FILE).read_text(encoding="utf-8")
    turn_prompt = _build_turn_prompt(question, transcript, history)
    model = genai.GenerativeModel(model_name="gemini-2.5-flash", system_instruction=system_prompt)
    answer = (model.generate_content(turn_prompt).text or "").strip()
    if not answer:
        raise RuntimeError("Gemini fallback returned an empty response")
    return answer


async def answer_question(video_id: str, question: str, transcript: str,
                           history: list[dict] | None = None) -> dict:
    history = history or []
    label = f"{video_id}-{len(history) + 1}"
    try:
        answer = await _ask_adal(question, transcript, history, label)
        return {"answer": answer, "source": "adal"}
    except Exception as adal_error:
        print(f"[AdaL fallback] reason: {adal_error}")  # NEW: visible in console immediately
        log_event({"type": "fallback.triggered", "reason": str(adal_error)}, label)
        try:
            answer = _ask_gemini(question, transcript, history)
            return {"answer": answer, "source": "gemini_fallback"}
        except Exception as gemini_error:
            raise RuntimeError(f"Both AdaL and Gemini fallback failed: {adal_error} | {gemini_error}")