import os
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatPayload(BaseModel):
    system: str
    messages: List[ChatMessage]

@app.post("/api/chat")
async def handle_cohere_chat(payload: ChatPayload):
    api_key = os.getenv("COHERE_API_KEY")
    if not api_key:
        print("❌ CRITICAL ERROR: COHERE_API_KEY environment variable is missing!")
        raise HTTPException(status_code=500, detail="Missing Cohere API Key.")

    # Convert frontend logs directly into Cohere's expected chat history array
    cohere_chat_history = []
    
    # Cohere expects everything except the very last message to be in chat_history
    # Roles map as: 'user' -> 'USER', 'assistant' -> 'CHATBOT'
    for msg in payload.messages[:-1]:
        if not msg.content.strip():
            continue
        role_map = "USER" if msg.role == "user" else "CHATBOT"
        cohere_chat_history.append({
            "role": role_map,
            "message": msg.content
        })

    # The last message from the user goes into the main 'message' parameter
    last_user_message = payload.messages[-1].content if payload.messages else ""

    # Build the Cohere payload (Switch model below if desired!)
    cohere_payload = {
        "model": "command-r-plus-08-2024",       # Powerful, enterprise-grade model
        "message": last_user_message,
        "chat_history": cohere_chat_history,
        "preamble": payload.system,              # ARIA personality system prompt
        "temperature": 0.3
    }

    url = "https://api.cohere.com/v1/chat"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(url, json=cohere_payload, headers=headers, timeout=60)
        
        # Always log response status for debugging
        print(f"📡 Cohere Status: {response.status_code}")

        if response.status_code != 200:
            print(f"❌ Cohere API Error ({response.status_code}): {response.text}")
            raise HTTPException(status_code=response.status_code, detail=f"Cohere Rejected Request: {response.text}")
            
        data = response.json()

        if not isinstance(data, dict) or 'text' not in data:
            raise HTTPException(status_code=500, detail="Unexpected response format from Cohere.")

        bot_reply = data['text']
        return {"reply": bot_reply}
        
    except HTTPException:
        raise
    except requests.exceptions.RequestException as e:
        print(f"❌ Network Error connecting to Cohere: {e}")
        raise HTTPException(status_code=503, detail="Service Unavailable: Unable to connect to Cohere API. Please check your internet connection or try again later.")
    except Exception as e:
        print(f"❌ Python Cohere Endpoint Exception: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
