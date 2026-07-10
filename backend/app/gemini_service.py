import re
import json
from youtube_transcript_api import YouTubeTranscriptApi
import google.generativeai as genai
from app.config import settings

def extract_youtube_id(url: str) -> str:
    # Pattern to match various formats of youtube links
    pattern = r'(?:https?:\/\/)?(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})'
    match = re.search(pattern, url)
    return match.group(1) if match else None

from fastapi import HTTPException, status
from youtube_transcript_api._errors import IpBlocked

import os

def fetch_youtube_transcript(video_id: str) -> str:
    cache_dir = os.path.join("static", "transcripts")
    cache_file = os.path.join(cache_dir, f"{video_id}.txt")
    
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return f.read()
        except:
            pass

    try:
        transcript = YouTubeTranscriptApi().fetch(video_id)
        text = " ".join([snippet.text.strip() for snippet in transcript])
        
        os.makedirs(cache_dir, exist_ok=True)
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                f.write(text)
        except Exception as e:
            print(f"Warning: Failed to cache transcript: {e}")
            
        return text
    except IpBlocked:
        print(f"IP Blocked by YouTube for {video_id}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="YouTube has temporarily blocked transcript requests from this server's IP address. Please try again later."
        )
    except Exception as e:
        print(f"Error fetching transcript for {video_id}: {e}")
        return None

class GeminiService:
    @staticmethod
    def process_transcript(transcript: str, difficulty: str = "Medium", question_count: int = 5) -> dict:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not configured in settings.")

        genai.configure(api_key=api_key)
        # Utilize gemini-2.5-flash for rapid, lightweight API operations
        system_instruction = (
            "You are a highly efficient AI learning engine. Convert the provided YouTube video transcript "
            "into structured learning material. You must output valid JSON matching this schema exactly:\n"
            "{\n"
            "  \"summary\": {\n"
            "    \"bullet_points\": [],\n"
            "    \"tldr\": \"\",\n"
            "    \"key_points\": []\n"
            "  },\n"
            "  \"notes\": {\n"
            "    \"sections\": [\n"
            "      {\n"
            "        \"title\": \"\",\n"
            "        \"content\": []\n"
            "      }\n"
            "    ]\n"
            "  },\n"
            "  \"quiz\": [\n"
            "    {\n"
            "      \"question\": \"\",\n"
            "      \"options\": [\"\", \"\", \"\", \"\"],\n"
            "      \"answer\": \"\"\n"
            "    }\n"
            "  ],\n"
            "  \"topics\": [\n"
            "    \"Introduction\",\n"
            "    \"Main Concept\",\n"
            "    \"Explanation\",\n"
            "    \"Conclusion\"\n"
            "  ]\n"
            "}\n\n"
            "Rules:\n"
            "1. Summary bullet_points: max 8 strings.\n"
            "2. Summary tldr: max 3 lines/sentences.\n"
            "3. Summary key_points: max 5 strings.\n"
            "4. Notes sections: 4 to 6 sections. Each section must have a title and a content list containing short structured educational sentences.\n"
            f"5. Quiz: Generate exactly {question_count} MCQs. The difficulty of these questions must be {difficulty}. Each question must have: question, options (exactly 4 strings), and answer (which must exactly match one of the options).\n"
            "6. Topics: Always return exactly: \"Introduction\", \"Main Concept\", \"Explanation\", \"Conclusion\".\n"
            "7. No markdown formatting. No commentary. No JSON packaging like ```json. Output valid raw JSON only."
        )

        model = genai.GenerativeModel(
            'gemini-2.5-flash',
            system_instruction=system_instruction
        )

        response = model.generate_content(
            contents=f"Transcript:\n{transcript}",
            generation_config={"response_mime_type": "application/json"}
        )

        # Parse output JSON
        data = json.loads(response.text.strip())
        return data

    @staticmethod
    def generate_quiz_only(transcript: str, difficulty: str = "Medium", question_count: int = 5) -> list:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not configured in settings.")

        genai.configure(api_key=api_key)
        system_instruction = (
            "You are a highly efficient AI learning engine. Generate a quiz based on the provided video transcript. "
            "You must output a valid JSON array exactly matching this schema:\n"
            "[\n"
            "  {\n"
            "    \"question\": \"\",\n"
            "    \"options\": [\"\", \"\", \"\", \"\"],\n"
            "    \"answer\": \"\"\n"
            "  }\n"
            "]\n\n"
            "Rules:\n"
            f"1. Generate exactly {question_count} MCQs.\n"
            f"2. The difficulty of these questions must be {difficulty}.\n"
            "3. Each question must have exactly 4 options. The answer must exactly match one of the options.\n"
            "4. No markdown formatting. No JSON packaging like ```json. Output valid raw JSON array only."
        )

        model = genai.GenerativeModel(
            'gemini-2.5-flash',
            system_instruction=system_instruction
        )

        response = model.generate_content(
            contents=f"Transcript:\n{transcript}",
            generation_config={"response_mime_type": "application/json"}
        )

        data = json.loads(response.text.strip())
        if isinstance(data, list):
            data = data[:question_count]
        elif isinstance(data, dict) and "quiz" in data:
            data = data["quiz"][:question_count]
        return data
