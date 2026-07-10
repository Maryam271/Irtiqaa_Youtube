from app.config import settings
import google.generativeai as genai
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import json

genai.configure(api_key=settings.GEMINI_API_KEY)

class AIService:
    
    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type((Exception)),
        reraise=True
    )
    def generate_content(self, prompt: str, system_instruction: str = None, schema: dict = None) -> str:
        """
        Generates content using Gemini.
        If schema is provided, it enforces JSON output matching the schema.
        Includes retries and timeout handling natively via the SDK/Tenacity.
        """
        kwargs = {}
        if schema:
            kwargs["generation_config"] = genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=schema,
            )
        elif system_instruction:
            # If system_instruction asks for JSON, we should set mime type
            if "json" in system_instruction.lower():
                kwargs["generation_config"] = {"response_mime_type": "application/json"}
        
        if system_instruction:
            model = genai.GenerativeModel("gemini-2.5-flash", system_instruction=system_instruction)
        else:
            model = genai.GenerativeModel("gemini-2.5-flash")

        response = model.generate_content(prompt, **kwargs)
        
        # Validate that the response text exists
        if not response.text:
            raise ValueError("Empty response received from Gemini API")
            
        return response.text

ai_service = AIService()
