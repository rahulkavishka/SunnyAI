import sys
import os
import webbrowser
from threading import Timer
from app import app  # Import your actual Flask app

# 1. CONFIGURATION
PORT = 5000
ROOT_URL = f"http://localhost:{PORT}"

# 2. PYINSTALLER PATH FIX
# This tells Flask where to find html/css when packed inside an EXE
if getattr(sys, 'frozen', False):
    app.template_folder = os.path.join(sys._MEIPASS, 'templates')
    app.static_folder = os.path.join(sys._MEIPASS, 'static')

# 3. BROWSER LAUNCHER
def open_browser():
    """Wait 1.5 seconds for server to start, then open browser"""
    print(f"Opening browser at {ROOT_URL}...")
    webbrowser.open_new(ROOT_URL)

if __name__ == "__main__":
    print("="*50)
    print("Starting SunnyAI Weather Agent...")
    print("="*50)
    
    # Schedule browser to open after server starts
    Timer(1.5, open_browser).start()
    
    # Run the Flask App
    # use_reloader=False is important for PyInstaller to prevent duplicate threads
    app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)