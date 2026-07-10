import os
import json
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound, IpBlocked
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from openai import OpenAI
import yt_dlp
import subprocess
import uuid
from app.config import settings

class TranscriptService:
    def __init__(self):
        self.cache_dir = os.path.join("static", "transcripts")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.use_openai = bool(getattr(settings, "OPENAI_API_KEY", None))
        if self.use_openai:
            self.openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)

    def _get_cache_path(self, video_id: str) -> str:
        return os.path.join(self.cache_dir, f"{video_id}.txt")

    def _read_cache(self, video_id: str) -> str:
        path = self._get_cache_path(video_id)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    def _write_cache(self, video_id: str, text: str):
        path = self._get_cache_path(video_id)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except Exception as e:
            print(f"Warning: Failed to write transcript cache: {e}")

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type((Exception)), # We might want to be specific, but let's retry general errors
        reraise=True
    )
    def _fetch_youtube_api(self, youtube_url: str) -> str:
        import re
        match = re.search(r'(?:v=|\/)([0-9A-Za-z_-]{11}).*', youtube_url)
        yt_id = match.group(1) if match else None
        if not yt_id:
            raise Exception("Could not extract YouTube video ID from URL.")
            
        ytt_api = YouTubeTranscriptApi()
        transcript_list = ytt_api.list(yt_id)
        
        # Get the first available transcript
        for t in transcript_list:
            transcript_data = t.fetch()
            return " ".join([snippet.text.strip() for snippet in transcript_data])
            
        raise Exception("No transcripts found in the list.")

    def _fallback_whisper(self, youtube_url: str) -> str:
        print("Whisper fallback started")
        if not self.use_openai:
            raise Exception("Configuration Error: OPENAI_API_KEY is missing from backend .env. Whisper fallback cannot proceed.")
            
        uuid_hex = uuid.uuid4().hex
        outtmpl = f"temp_{uuid_hex}.%(ext)s"
        audio_file = f"temp_{uuid_hex}.mp3"
        
        try:
            # Download audio using yt-dlp
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': outtmpl,
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'extractor_args': {'youtube': ['player_client=ios,android,web']},
                'retries': 10,
                'fragment_retries': 10,
                'file_access_retries': 10,
                'quiet': True,
                'no_warnings': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([youtube_url])
                
            print("Audio downloaded")
            
            # Use OpenAI Whisper API
            print("Whisper request sent")
            with open(audio_file, "rb") as af:
                transcription = self.openai_client.audio.transcriptions.create(
                  model="whisper-1", 
                  file=af
                )
            
            print("Transcript generated")
            return transcription.text
        except Exception as e:
            print(f"Whisper fallback failed: {e}")
            raise Exception(f"Whisper fallback failed: {e}")
        finally:
            # Cleanup
            if os.path.exists(audio_file):
                os.remove(audio_file)
            # In case the original .webm/.m4a is left behind
            for ext in ['.webm', '.m4a']:
                orig_file = f"temp_{uuid_hex}{ext}"
                if os.path.exists(orig_file):
                    os.remove(orig_file)

    def get_transcript(self, video_id: str, youtube_url: str) -> str:
        print("TRANSCRIPT STARTED")
        # 1. Check cache
        print("Checking cache")
        cached = self._read_cache(video_id)
        if cached:
            return cached

        # 2. Try YouTube Transcript API
        print("YouTube transcript attempt")
        text = None
        try:
            text = self._fetch_youtube_api(youtube_url)
        except IpBlocked:
            print(f"YouTube failed: IP Blocked by YouTube for {video_id}. Attempting fallback...")
        except (TranscriptsDisabled, NoTranscriptFound) as e:
            print(f"YouTube failed: No captions found on YouTube for {video_id}: {e}. Attempting fallback...")
        except Exception as e:
            print(f"YouTube failed: Failed to fetch transcript from YouTube API: {e}. Attempting fallback...")
            
        # 3. Fallback to Whisper
        if not text:
            text = self._fallback_whisper(youtube_url)

        if text:
            # 4. Save cache
            print("Transcript saved")
            self._write_cache(video_id, text)
            return text
            
        raise Exception("Failed to extract transcript from YouTube and fallback Whisper API.")

transcript_service = TranscriptService()
