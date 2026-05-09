import subprocess
import sys
import os

def check_health():
    print(f"🔍 Testing MCP Server Startup...")
    print(f"📂 Current Directory: {os.getcwd()}")
    print(f"🐍 Python Executable: {sys.executable}")
    
    # Try to start the server and read its initialization
    try:
        # We start the server and immediately try to read its output
        process = subprocess.Popen(
            [sys.executable, "mcp_server.py"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        print("⏳ Waiting for server response...")
        # A healthy MCP server won't print anything to stdout until it gets a JSON-RPC message,
        # but it might print errors to stderr immediately.
        try:
            stdout, stderr = process.communicate(timeout=5)
            print("✅ Server exited normally (this is unexpected for a long-running server).")
        except subprocess.TimeoutExpired:
            print("✅ Server is running (timed out as expected).")
            process.kill()
            return
            
        if stderr:
            print(f"❌ SERVER ERROR DETECTED:\n{stderr}")
        else:
            print("❓ Server started but produced no output/errors.")
            
    except Exception as e:
        print(f"❌ FAILED TO LAUNCH: {str(e)}")

if __name__ == "__main__":
    check_health()
