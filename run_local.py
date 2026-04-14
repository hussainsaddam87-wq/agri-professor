"""Run CROP AI server locally with Groq or Ollama."""
import sys, os

# Load .env if exists
env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(env_file):
    for line in open(env_file):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("KB_PATH", os.path.join(os.path.dirname(__file__), "..", "crop_ai", "knowledge", "knowledge_base.json"))

backend = "Groq (Llama 3.3 70B)" if os.environ.get("GROQ_API_KEY") else "Ollama (local)"
print(f"Backend: {backend}")

from app.server import app
app.run(host="0.0.0.0", port=5000, debug=False)
