import streamlit as st
import requests
import json
import time
from pathlib import Path
import os
from config import FASTAPI_HOST, FASTAPI_PORT, EXPORTS_DIR

# Streamlit page configuration
st.set_page_config(
    page_title="Podcast Transcription & Chat",
    page_icon="🎙️",
    layout="wide"
)

# API base URL
API_BASE = f"http://{FASTAPI_HOST}:{FASTAPI_PORT}"

def main():
    st.title("🎙️ Podcast Transcription & Chat")
    st.markdown("Transform YouTube podcasts into interactive conversations")
    
    # Initialize session state
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "transcript" not in st.session_state:
        st.session_state.transcript = None
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "page" not in st.session_state:
        st.session_state.page = "New Transcription"
    
    # Sidebar for navigation
    with st.sidebar:
        st.header("🎙️ Navigation")
        
        # Status indicators
        if st.session_state.session_id:
            st.success("✅ Session Active")
        if st.session_state.transcript:
            st.success("✅ Transcript Ready")
        if st.session_state.chat_history:
            st.info(f"💬 {len(st.session_state.chat_history)} Chat Messages")
        
        st.markdown("---")
        
        page = st.selectbox("Choose an action:", [
            "New Transcription",
            "Chat with Transcript", 
            "Export & Download",
            "Previous Sessions"
        ], index=["New Transcription", "Chat with Transcript", "Export & Download", "Previous Sessions"].index(st.session_state.page) if st.session_state.page in ["New Transcription", "Chat with Transcript", "Export & Download", "Previous Sessions"] else 0)
        
        st.session_state.page = page
    
    if page == "New Transcription":
        transcription_page()
    elif page == "Chat with Transcript":
        chat_page()
    elif page == "Export & Download":
        export_page()
    elif page == "Previous Sessions":
        sessions_page()

def transcription_page():
    st.header("Step 1: Download & Transcribe")
    
    # URL input
    url = st.text_input(
        "Enter YouTube URL:",
        placeholder="https://www.youtube.com/watch?v=..."
    )
    
    # Download buttons
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        if st.button("🎵 Download Audio (Recommended)", type="primary", disabled=not url, use_container_width=True):
            download_content(url, "audio")
    
    with col2:
        if st.button("📹 Download Video", disabled=not url, use_container_width=True):
            download_content(url, "video")
    
    with col3:
        if st.button("🎯 Transcribe", disabled=not st.session_state.session_id, use_container_width=True):
            transcribe_content()
    
    # Show transcript with export options
    if st.session_state.transcript:
        st.markdown("---")
        
        # Transcript header with export buttons
        col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])
        with col1:
            st.subheader("📝 Transcript")
        with col2:
            transcript_text = st.session_state.transcript["text"]
            st.download_button(
                label="📋 Copy Text",
                data=transcript_text,
                file_name="transcript.txt",
                mime="text/plain",
                help="Download transcript as text file"
            )
        with col3:
            if st.button("📄 TXT", help="Export as text file"):
                export_transcript("txt")
        with col4:
            if st.button("🎬 SRT", help="Export as subtitle file"):
                export_transcript("srt")
        with col5:
            if st.button("📊 JSON", help="Export as JSON file"):
                export_transcript("json")
        
        # Transcript display with copy functionality
        transcript_text = st.session_state.transcript["text"]
        
        # Add a code block for easy copying
        with st.expander("📄 Full Transcript (Click to expand/copy)", expanded=False):
            st.code(transcript_text, language=None)
        
        # Also show in text area for editing/viewing
        st.text_area(
            "Transcript Preview:",
            value=transcript_text[:1000] + "..." if len(transcript_text) > 1000 else transcript_text,
            height=200,
            help="Preview of transcript. Use the expander above to see the full text.",
            disabled=True
        )
        
        # Quick chat section
        st.markdown("---")
        st.subheader("💬 Ask Questions About This Transcript")
        
        # Data source announcement
        st.info(f"🤖 **AI Assistant Context:** I'm analyzing the transcript from session {st.session_state.session_id[:8]}... containing {len(transcript_text.split())} words. All answers are based on this transcript content.")
        
        # Question guidance
        with st.expander("💡 What can I ask about?", expanded=False):
            st.markdown("""
            **✅ Good questions:**
            - "What are the main topics discussed?"
            - "What did the speaker say about [topic]?"
            - "Can you summarize the key points?"
            - "What examples were given?"
            - "Who was mentioned in the conversation?"
            
            **❌ Questions I won't answer:**
            - General knowledge not in the video
            - Current events outside the transcript
            - Personal advice or recommendations
            - Questions about other videos/content
            """)
        
        # Display recent chat messages
        if st.session_state.chat_history:
            with st.expander("Recent Chat Messages", expanded=True):
                for chat in st.session_state.chat_history[-3:]:  # Show last 3 messages
                    st.markdown(f"**Q:** {chat['question']}")
                    st.markdown(f"**A:** {chat['answer']}")
                    st.markdown("---")
        
        # Chat input
        chat_input = st.chat_input("Ask a question about this specific video/podcast content...")
        if chat_input:
            handle_chat_message(chat_input)
        
        # Link to full chat
        if st.button("💬 Open Full Chat Interface"):
            st.session_state.page = "Chat with Transcript"
            st.rerun()

def download_content(url, content_type):
    endpoint = "/download-audio" if content_type == "audio" else "/download-video"
    spinner_text = f"Downloading {content_type}..."
    
    with st.spinner(spinner_text):
        try:
            response = requests.post(f"{API_BASE}{endpoint}", params={"url": url})
            if response.status_code == 200:
                data = response.json()
                st.session_state.session_id = data["session_id"]
                st.success(f"✅ Downloaded: {data['title']}")
                st.info(f"Duration: {data['duration']//60} minutes")
                if content_type == "video":
                    st.info("📹 Video downloaded. Audio extracted for transcription.")
            else:
                st.error(f"Error: {response.json().get('detail', 'Unknown error')}")
        except Exception as e:
            st.error(f"Connection error: {str(e)}")

def transcribe_content():
    with st.spinner("Transcribing audio (this may take a few minutes)..."):
        try:
            response = requests.post(
                f"{API_BASE}/transcribe", 
                params={"session_id": st.session_state.session_id}
            )
            if response.status_code == 200:
                st.session_state.transcript = response.json()
                st.success("✅ Transcription completed!")
                st.balloons()
            else:
                st.error(f"Error: {response.json().get('detail', 'Unknown error')}")
        except Exception as e:
            st.error(f"Connection error: {str(e)}")

def handle_chat_message(message):
    # Add to chat history immediately
    st.session_state.chat_history.append({"question": message, "answer": ""})
    
    with st.spinner("🤔 Thinking..."):
        try:
            response = requests.post(
                f"{API_BASE}/chat",
                params={
                    "session_id": st.session_state.session_id,
                    "message": message
                }
            )
            
            if response.status_code == 200:
                answer = response.json()["response"]
                st.session_state.chat_history[-1]["answer"] = answer
                st.success("✅ Response generated!")
                st.rerun()
            else:
                error_msg = f"Error: {response.json().get('detail', 'Unknown error')}"
                st.session_state.chat_history[-1]["answer"] = error_msg
                st.error(error_msg)
                
        except Exception as e:
            error_msg = f"Connection error: {str(e)}"
            st.session_state.chat_history[-1]["answer"] = error_msg
            st.error(error_msg)

def chat_page():
    st.header("Step 2: Chat with Your Podcast")
    
    if not st.session_state.transcript:
        st.warning("⚠️ Please transcribe a podcast first in the 'New Transcription' section.")
        return
    
    # Clear data source announcement
    transcript_text = st.session_state.transcript["text"]
    word_count = len(transcript_text.split())
    
    st.info(f"🤖 **AI Context:** Analyzing transcript from session {st.session_state.session_id[:8]}... ({word_count:,} words)")
    st.success(f"📊 **Data Source:** All responses are based on the loaded transcript content. The AI has access to the full {word_count:,} word transcript.")
    
    # Question guidance
    with st.expander("💡 Question Guidelines - What can I ask?", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("""
            **✅ Ask about this video:**
            - Main topics and themes
            - Speaker quotes and opinions
            - Examples and stories mentioned
            - Key points and takeaways
            - People/companies discussed
            - Timeline of events in video
            """)
        with col2:
            st.markdown("""
            **❌ I won't answer:**
            - General knowledge questions
            - Current events not in video
            - Other videos or content
            - Personal advice/recommendations
            - Hypothetical scenarios
            - Technical help unrelated to content
            """)
    
    # Display chat history
    for i, chat in enumerate(st.session_state.chat_history):
        with st.chat_message("user"):
            st.write(chat["question"])
        with st.chat_message("assistant"):
            st.markdown(chat["answer"])
    
    # Chat input
    if prompt := st.chat_input("Ask a question about this specific video/podcast content..."):
        # Add user message to chat
        st.session_state.chat_history.append({"question": prompt, "answer": ""})
        
        # Display user message
        with st.chat_message("user"):
            st.write(prompt)
        
        # Get AI response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    response = requests.post(
                        f"{API_BASE}/chat",
                        params={
                            "session_id": st.session_state.session_id,
                            "message": prompt
                        }
                    )
                    
                    if response.status_code == 200:
                        answer = response.json()["response"]
                        st.markdown(answer)
                        # Update chat history
                        st.session_state.chat_history[-1]["answer"] = answer
                    else:
                        error_msg = f"Error: {response.json().get('detail', 'Unknown error')}"
                        st.error(error_msg)
                        st.session_state.chat_history[-1]["answer"] = error_msg
                        
                except Exception as e:
                    error_msg = f"Connection error: {str(e)}"
                    st.error(error_msg)
                    st.session_state.chat_history[-1]["answer"] = error_msg

def export_page():
    st.header("Step 3: Export & Download")
    
    if not st.session_state.transcript:
        st.warning("⚠️ Please transcribe a podcast first.")
        return
    
    st.subheader("Export Transcript")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("Export as TXT"):
            export_transcript("txt")
    
    with col2:
        if st.button("Export as SRT"):
            export_transcript("srt")
    
    with col3:
        if st.button("Export as JSON"):
            export_transcript("json")
    
    st.subheader("Export Chat Conversation")
    
    if st.session_state.chat_history:
        if st.button("Export Chat as Markdown"):
            export_chat()
    else:
        st.info("No chat history to export yet.")
    
    # Show available exports
    st.subheader("Available Downloads")
    if st.session_state.session_id:
        show_available_exports()

def export_transcript(format_type):
    try:
        response = requests.get(
            f"{API_BASE}/export-transcript/{st.session_state.session_id}",
            params={"format": format_type}
        )
        
        if response.status_code == 200:
            data = response.json()
            st.success(f"✅ Transcript exported as {format_type.upper()}")
            st.info(f"Saved to: {data['export_file']}")
        else:
            st.error(f"Export failed: {response.json().get('detail', 'Unknown error')}")
    except Exception as e:
        st.error(f"Export error: {str(e)}")

def export_chat():
    if not st.session_state.chat_history:
        return
    
    # Create markdown content
    markdown_content = "# Podcast Chat Conversation\n\n"
    
    for i, chat in enumerate(st.session_state.chat_history, 1):
        markdown_content += f"## Question {i}\n\n"
        markdown_content += f"**Q:** {chat['question']}\n\n"
        markdown_content += f"**A:** {chat['answer']}\n\n---\n\n"
    
    # Save to file
    chat_file = EXPORTS_DIR / f"{st.session_state.session_id}_chat.md"
    
    try:
        with open(chat_file, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        st.success("✅ Chat conversation exported as Markdown")
        st.info(f"Saved to: {chat_file}")
        
    except Exception as e:
        st.error(f"Chat export error: {str(e)}")

def show_available_exports():
    session_files = list(EXPORTS_DIR.glob(f"{st.session_state.session_id}*"))
    
    if session_files:
        st.write("📁 **Generated Files:**")
        for file in session_files:
            col1, col2 = st.columns([3, 1])
            with col1:
                st.write(f"• {file.name}")
            with col2:
                # Read file content for download
                with open(file, 'rb') as f:
                    st.download_button(
                        label="📥",
                        data=f.read(),
                        file_name=file.name,
                        key=f"download_{file.name}"
                    )
    else:
        st.info("No exported files yet.")

def sessions_page():
    st.header("Previous Sessions")
    
    try:
        response = requests.get(f"{API_BASE}/sessions")
        if response.status_code == 200:
            sessions = response.json()
            
            if sessions:
                for session in sessions:
                    with st.expander(f"Session: {session['session_id'][:8]}..."):
                        st.write("**Preview:**")
                        st.write(session['preview'])
                        
                        if st.button(f"Load Session", key=f"load_{session['session_id']}"):
                            st.session_state.session_id = session['session_id']
                            st.session_state.transcript = None  # Will be loaded when needed
                            st.session_state.chat_history = []
                            st.success("Session loaded! Go to 'Chat with Transcript'.")
                            st.rerun()
            else:
                st.info("No previous sessions found.")
        else:
            st.error("Failed to load sessions.")
    except Exception as e:
        st.error(f"Connection error: {str(e)}")

if __name__ == "__main__":
    # Check if backend is running
    try:
        response = requests.get(f"{API_BASE}/sessions", timeout=2)
        main()
    except requests.exceptions.RequestException:
        st.error("🚨 Backend server is not running!")
        st.markdown("""
        **To start the backend:**
        1. Open a terminal in the project directory
        2. Run: `python backend.py`
        3. Wait for "Whisper model loaded successfully!"
        4. Refresh this page
        """)
        st.stop()