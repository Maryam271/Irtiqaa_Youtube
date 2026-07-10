from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.video_chat_agent import answer_question

router = APIRouter()
_chat_history: dict[str, list[dict]] = {}


class ChatRequest(BaseModel):
    video_id: str
    question: str


class ChatResponse(BaseModel):
    answer: str
    source: str


async def get_transcript_for_video(video_id: str) -> str:
    from app.database import SessionLocal
    from app.models import Video
    from sqlalchemy.future import select

    try:
        vid_id = int(video_id)
    except ValueError:
        raise Exception("Invalid video ID format")

    async with SessionLocal() as db:
        result = await db.execute(select(Video).where(Video.id == vid_id))
        video = result.scalars().first()
        if not video or not video.transcript:
            raise Exception("No transcript found")
        return video.transcript


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    question = (req.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    question = question[:1000]

    try:
        transcript = await get_transcript_for_video(req.video_id)
    except Exception as e:
        print(f"Error fetching transcript for chat: {e}")
        raise HTTPException(status_code=404, detail="Generate notes for this video first.")

    history = _chat_history.setdefault(req.video_id, [])
    try:
        result = await answer_question(req.video_id, question, transcript, history)
    except Exception as e:
        print(f"Error answering question: {e}")
        raise HTTPException(status_code=503, detail="Sorry, I couldn't process that — please try again.")

    history.append({"question": question, "answer": result["answer"]})
    history[:] = history[-5:]
    return ChatResponse(answer=result["answer"], source=result["source"])