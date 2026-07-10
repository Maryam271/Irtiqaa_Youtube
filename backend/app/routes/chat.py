from fastapi import APIRouter
from pydantic import BaseModel
from typing import List
from groq import Groq
from app.config import settings

router = APIRouter(prefix="/api/v1", tags=["Chat"])

client = Groq(api_key=settings.GROQ_API_KEY)


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    user_id: str
    goal_id: str
    goal_title: str
    completed_tasks: int
    total_tasks: int
    current_streak: int
    messages: List[ChatMessage]


@router.post("/chat")
async def chat_with_coach(payload: ChatRequest):
    try:
        system_prompt = (
            f"You are an empathetic AI goal coach for Irtiqaa app. "
            f"User is working on: {payload.goal_title}. "
            f"Progress: {payload.completed_tasks}/{payload.total_tasks} tasks. "
            f"Streak: {payload.current_streak} days. "
            f"Give short, warm, practical advice. Max 3 sentences per response."
        )

        # Build messages list for Groq (system + conversation history)
        messages = [{"role": "system", "content": system_prompt}]
        for msg in payload.messages:
            role = msg.role if msg.role == "user" else "assistant"
            messages.append({"role": role, "content": msg.content})

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=messages,
            temperature=0.8,
            max_tokens=200,
        )

        reply = response.choices[0].message.content.strip()
        return {"reply": reply}

    except Exception as e:
        error_str = str(e)
        if "429" in error_str or "rate_limit" in error_str.lower() or "quota" in error_str.lower():
            return {
                "reply": "I'm a bit busy right now 🌸 Try again in a moment. You're doing great — keep going!"
            }
        return {
            "reply": "I'm having trouble connecting right now. Keep pushing forward — you've got this! 💪"
        }
