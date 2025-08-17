from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import whisper
import yt_dlp
import os
import json
import uuid
from pathlib import Path
from pydub import AudioSegment
import openai
from typing import List, Dict
import aiofiles
from config import *

app = FastAPI(title="Podcast Transcription API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables
whisper_model = None
transcription_sessions = {}

def load_whisper_model():
    global whisper_model
    if whisper_model is None:
        print(f"Loading Whisper {WHISPER_MODEL} model...")
        whisper_model = whisper.load_model(WHISPER_MODEL)
    return whisper_model

@app.on_event("startup")
async def startup_event():
    load_whisper_model()
    print("Whisper model loaded successfully!")

@app.post("/download-audio")
async def download_audio(url: str):
    try:
        session_id = str(uuid.uuid4())
        audio_file = AUDIO_DIR / f"{session_id}.wav"
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': str(AUDIO_DIR / f"{session_id}.%(ext)s"),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
                'preferredquality': '192',
            }],
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get('title', 'Unknown')
            duration = info.get('duration', 0)
        
        return {
            "session_id": session_id,
            "title": title,
            "duration": duration,
            "audio_file": str(audio_file)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error downloading audio: {str(e)}")

@app.post("/download-video")
async def download_video(url: str):
    try:
        session_id = str(uuid.uuid4())
        
        ydl_opts = {
            'format': 'best[height<=720]',  # Limit to 720p for faster download
            'outtmpl': str(AUDIO_DIR / f"{session_id}.%(ext)s"),
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get('title', 'Unknown')
            duration = info.get('duration', 0)
            ext = info.get('ext', 'mp4')
        
        video_file = AUDIO_DIR / f"{session_id}.{ext}"
        
        # Extract audio from video for transcription
        audio_file = AUDIO_DIR / f"{session_id}.wav"
        audio = AudioSegment.from_file(str(video_file))
        audio.export(str(audio_file), format="wav")
        
        return {
            "session_id": session_id,
            "title": title,
            "duration": duration,
            "video_file": str(video_file),
            "audio_file": str(audio_file)
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error downloading video: {str(e)}")

@app.post("/transcribe")
async def transcribe_audio(session_id: str):
    try:
        audio_file = AUDIO_DIR / f"{session_id}.wav"
        
        if not audio_file.exists():
            raise HTTPException(status_code=404, detail="Audio file not found")
        
        model = load_whisper_model()
        result = model.transcribe(str(audio_file))
        
        transcript_data = {
            "session_id": session_id,
            "text": result["text"],
            "segments": result["segments"]
        }
        
        # Save transcript
        transcript_file = TRANSCRIPTS_DIR / f"{session_id}.json"
        async with aiofiles.open(transcript_file, 'w') as f:
            await f.write(json.dumps(transcript_data, indent=2))
        
        transcription_sessions[session_id] = transcript_data
        
        return transcript_data
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error transcribing audio: {str(e)}")

@app.post("/chat")
async def chat_with_transcript(session_id: str, message: str):
    try:
        if session_id not in transcription_sessions:
            # Try to load from file
            transcript_file = TRANSCRIPTS_DIR / f"{session_id}.json"
            if transcript_file.exists():
                async with aiofiles.open(transcript_file, 'r') as f:
                    content = await f.read()
                    transcription_sessions[session_id] = json.loads(content)
            else:
                raise HTTPException(status_code=404, detail="Transcript not found")
        
        transcript = transcription_sessions[session_id]["text"]
        
        if not OPENAI_API_KEY:
            raise HTTPException(status_code=500, detail="OpenAI API key not configured")
        
        
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": f"""You are a focused transcript analyzer. Your ONLY job is to answer questions about the specific podcast/video transcript provided below. 

**TRANSCRIPT CONTENT:**
{transcript}

**STRICT RULES:**
1. ONLY answer questions about THIS specific transcript content
2. If asked about anything not in the transcript, respond: "I can only answer questions about the content in this specific transcript. Please ask about topics, people, or events mentioned in this video."
3. Do NOT provide general knowledge or information outside this transcript
4. Do NOT answer hypothetical questions unrelated to the content
5. Do NOT give advice, opinions, or information not directly from the transcript
6. Always quote specific parts of the transcript when possible
7. If the transcript doesn't contain enough information to answer, say so clearly

**EXAMPLES OF WHAT TO REJECT:**
- General knowledge questions ("What is AI?", "How does photosynthesis work?")
- Current events not in the transcript
- Personal advice or recommendations
- Hypothetical scenarios
- Questions about other videos/content

**WHAT TO ANSWER:**
- What topics were discussed in this video?
- What did [speaker] say about [topic mentioned in transcript]?
- Can you summarize the main points?
- What examples were given about [topic in transcript]?"""},
                {"role": "user", "content": message}
            ],
            max_tokens=1000,
            temperature=0.3
        )
        
        return {
            "response": response.choices[0].message.content,
            "session_id": session_id
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in chat: {str(e)}")

@app.get("/export-transcript/{session_id}")
async def export_transcript(session_id: str, format: str = "txt"):
    try:
        if session_id not in transcription_sessions:
            transcript_file = TRANSCRIPTS_DIR / f"{session_id}.json"
            if transcript_file.exists():
                async with aiofiles.open(transcript_file, 'r') as f:
                    content = await f.read()
                    transcription_sessions[session_id] = json.loads(content)
            else:
                raise HTTPException(status_code=404, detail="Transcript not found")
        
        transcript_data = transcription_sessions[session_id]
        export_file = EXPORTS_DIR / f"{session_id}_transcript.{format}"
        
        if format == "txt":
            async with aiofiles.open(export_file, 'w', encoding='utf-8') as f:
                await f.write(transcript_data["text"])
        elif format == "json":
            async with aiofiles.open(export_file, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(transcript_data, indent=2))
        elif format == "srt":
            srt_content = ""
            for i, segment in enumerate(transcript_data["segments"], 1):
                start_time = format_time_srt(segment["start"])
                end_time = format_time_srt(segment["end"])
                text = segment["text"].strip()
                srt_content += f"{i}\n{start_time} --> {end_time}\n{text}\n\n"
            
            async with aiofiles.open(export_file, 'w', encoding='utf-8') as f:
                await f.write(srt_content)
        
        return {"export_file": str(export_file), "format": format}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error exporting transcript: {str(e)}")

def format_time_srt(seconds):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

@app.get("/sessions")
async def get_sessions():
    sessions = []
    for file in TRANSCRIPTS_DIR.glob("*.json"):
        async with aiofiles.open(file, 'r') as f:
            content = await f.read()
            data = json.loads(content)
            sessions.append({
                "session_id": data["session_id"],
                "preview": data["text"][:100] + "..." if len(data["text"]) > 100 else data["text"]
            })
    return sessions

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=FASTAPI_HOST, port=FASTAPI_PORT)