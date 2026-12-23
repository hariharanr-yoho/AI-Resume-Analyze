import json
import logging
import uuid
import asyncio
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google import genai
app = FastAPI()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
client = genai.Client(api_key="YOUR_GEMINI_API_KEY")
MODEL = "gemini-2.5-flash"
TOKEN_LIMIT = 10000
TIMEOUT = 30
MAX_RETRIES = 2
class ResumeRequest(BaseModel):
    resume: str
@app.post("/analyze")
async def analyze_resume(request: ResumeRequest):
    request_id = str(uuid.uuid4())
    logger.info(f"Request started: {request_id}")
    if len(request.resume.split()) > TOKEN_LIMIT:
        logger.warning(f"Resume too large: {request_id}")
        raise HTTPException(
            status_code=413,
            detail="Resume is too large. Please upload a shorter resume."
        )
    prompt = f"""
    Analyze this resume and return valid JSON only.
    Resume:
    {request.resume}
    """
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    client.models.generate_content,
                    model=MODEL,
                    contents=prompt
                ),
                timeout=TIMEOUT
            )
            result = json.loads(response.text)
            logger.info(f"Request successful: {request_id}")
            return {
                "request_id": request_id,
                "result": result
            }
        except asyncio.TimeoutError:
            logger.error(f"Gemini timeout: {request_id}")
            if attempt < MAX_RETRIES:
                continue
            raise HTTPException(
                status_code=503,
                detail="The AI service is taking too long. Please try again."
            )
        except json.JSONDecodeError:
            logger.error(f"Invalid Gemini JSON: {request_id}")
            if attempt < MAX_RETRIES:
                continue
            raise HTTPException(
                status_code=502,
                detail="The AI returned an invalid response. Please try again."
            )
        except Exception as e:
            logger.error(f"Gemini error: {request_id}: {str(e)}")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(1)
                continue
            raise HTTPException(
                status_code=502,
                detail="Unable to process your request right now. Please try again."
            )
        
