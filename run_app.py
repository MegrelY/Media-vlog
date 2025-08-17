import subprocess
import time
import sys
import webbrowser
from pathlib import Path

def run_backend():
    """Start the FastAPI backend server"""
    print("Starting FastAPI backend...")
    return subprocess.Popen([
        sys.executable, "backend.py"
    ], cwd=Path(__file__).parent)

def run_frontend():
    """Start the Streamlit frontend"""
    print("Starting Streamlit frontend...")
    return subprocess.Popen([
        sys.executable, "-m", "streamlit", "run", "frontend.py",
        "--server.port=8501",
        "--server.address=localhost"
    ], cwd=Path(__file__).parent)

def main():
    print("🎙️ Starting Podcast Transcription App...")
    print("=" * 50)
    
    # Start backend
    backend_process = run_backend()
    
    # Wait for backend to start
    print("Waiting for backend to initialize...")
    time.sleep(3)
    
    # Start frontend
    frontend_process = run_frontend()
    
    # Wait a bit and open browser
    time.sleep(2)
    print("\n✅ App is starting!")
    print("📱 Frontend: http://localhost:8501")
    print("🔧 Backend API: http://localhost:8000")
    print("\n⚠️  Remember to set your OPENAI_API_KEY environment variable!")
    print("\nPress Ctrl+C to stop both servers...")
    
    try:
        # Open browser
        webbrowser.open("http://localhost:8501")
        
        # Wait for processes
        frontend_process.wait()
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        backend_process.terminate()
        frontend_process.terminate()
        print("✅ Servers stopped.")

if __name__ == "__main__":
    main()