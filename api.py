# api.py
import os
import json
import sys
from pathlib import Path


def _ensure_project_venv_python() -> None:
    """Re-exec with ./venv Python so `python api.py` works from any shell."""
    if __name__ != "__main__":
        return

    current_python = Path(sys.executable).resolve()
    project_python = Path(__file__).resolve().parent / "venv" / "Scripts" / "python.exe"

    if not project_python.exists():
        return

    if current_python == project_python.resolve():
        return

    os.execv(str(project_python), [str(project_python), __file__, *sys.argv[1:]])


_ensure_project_venv_python()

try:
    import requests
except ModuleNotFoundError as exc:
    raise ModuleNotFoundError(
        "Missing dependency. Activate the project venv and install requirements: "
        "venv\\Scripts\\Activate.ps1; pip install -r requirements.txt"
    ) from exc

from dotenv import load_dotenv, set_key
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel

load_dotenv()

from bot import chat, conversation_history
from tools import list_pods, list_namespaces, get_pod_status
from aws_tools import list_ec2_instances, get_cloudwatch_alarms
from jenkins_tools import list_jobs, get_failed_builds
from rag import load_runbooks, reload_runbooks as reload_rag_runbooks, collection

app = FastAPI()

ENV_FILE = Path(".env")


@app.get("/health")
async def health():
    """Public health check — no auth required."""
    return {"status": "ok"}


# ─── Chat ────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str

@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    """Chat endpoint — requires authentication."""
    reply = chat(req.message)
    return {"reply": reply}

@app.get("/chat/history")
async def get_history():
    """Get conversation history — requires authentication."""
    return {"history": conversation_history}

@app.delete("/chat/history")
async def clear_history():
    """Clear conversation history — requires authentication."""
    conversation_history.clear()
    conversation_history.append({
        "role": "system",
        "content": """You are a DevOps assistant specializing in 
        Kubernetes, AWS, and CI/CD pipelines. Be concise and practical."""
    })
    return {"status": "cleared"}


# ─── Credentials ─────────────────────────────────────────

class Credentials(BaseModel):
    jenkins_url:   str = ""
    jenkins_user:  str = ""
    jenkins_token: str = ""

@app.post("/credentials")
async def save_credentials(creds: Credentials):
    """Save credentials to .env file — reloads env so changes take effect immediately."""
    if creds.jenkins_url:
        set_key(ENV_FILE, "JENKINS_URL",   creds.jenkins_url)
    if creds.jenkins_user:
        set_key(ENV_FILE, "JENKINS_USER",  creds.jenkins_user)
    if creds.jenkins_token:
        set_key(ENV_FILE, "JENKINS_TOKEN", creds.jenkins_token)

    # Reload env so the running process picks up new values
    load_dotenv(override=True)

    # Reinitialise Jenkins client with new credentials
    import jenkins_tools
    from requests.auth import HTTPBasicAuth
    jenkins_tools.JENKINS_URL   = os.getenv("JENKINS_URL")
    jenkins_tools.JENKINS_USER  = os.getenv("JENKINS_USER")
    jenkins_tools.JENKINS_TOKEN = os.getenv("JENKINS_TOKEN")
    jenkins_tools.auth          = HTTPBasicAuth(
        jenkins_tools.JENKINS_USER,
        jenkins_tools.JENKINS_TOKEN
    )

    return {"status": "saved"}

@app.get("/credentials")
async def get_credentials():
    """Return current credentials — mask the token."""
    return {
        "jenkins_url":   os.getenv("JENKINS_URL", ""),
        "jenkins_user":  os.getenv("JENKINS_USER", ""),
        "jenkins_token": "***" if os.getenv("JENKINS_TOKEN") else "",
    }


# ─── Test connections ─────────────────────────────────────

@app.get("/test/jenkins")
async def test_jenkins():
    result = list_jobs()
    if "error" in result:
        return {"status": "error", "message": result["error"]}
    return {"status": "ok", "message": f"Connected — {result['count']} jobs found"}

@app.get("/test/aws")
async def test_aws():
    result = list_ec2_instances()
    if "error" in result:
        return {"status": "error", "message": result["error"]}
    return {"status": "ok", "message": f"Connected — {result['count']} instances found"}

@app.get("/test/kubernetes")
async def test_kubernetes():
    result = list_namespaces()
    if "error" in result:
        return {"status": "error", "message": result["error"]}
    return {"status": "ok", "message": f"Connected — {len(result.get('namespaces', []))} namespaces found"}


# ─── Infrastructure status ────────────────────────────────

@app.get("/status")
async def get_status():
    pods      = list_pods("default")
    instances = list_ec2_instances()
    alarms    = get_cloudwatch_alarms()
    jobs      = list_jobs()
    failed    = get_failed_builds()

    return {
        "kubernetes": {
            "pod_count":      len(pods.get("pods", [])),
            "pods_with_restarts": len([
                p for p in pods.get("pods", [])
                if p.get("restarts", 0) > 0
            ])
        },
        "aws": {
            "instance_count": instances.get("count", 0),
            "alarm_count":    alarms.get("count", 0),
        },
        "jenkins": {
            "job_count":    jobs.get("count", 0),
            "failing_count": failed.get("count", 0),
        }
    }


# ─── Runbooks ─────────────────────────────────────────────

@app.post("/runbooks/upload")
async def upload_runbook(file: UploadFile = File(...)):
    """Save uploaded .md file to runbooks/ folder and reload RAG."""
    if not file.filename.endswith(".md"):
        return {"status": "error", "message": "Only .md files allowed"}

    runbooks_dir = Path("runbooks")
    runbooks_dir.mkdir(exist_ok=True)

    content = await file.read()
    filepath = runbooks_dir / file.filename

    with open(filepath, "wb") as f:
        f.write(content)

    # Reload RAG with new file included
    reload_rag_runbooks()

    return {
        "status":   "ok",
        "filename": file.filename,
        "chunks":   collection.count()
    }

@app.get("/runbooks")
async def list_runbooks():
    """List all runbooks and chunk count."""
    runbooks_dir = Path("runbooks")
    files = list(runbooks_dir.glob("*.md")) if runbooks_dir.exists() else []

    runbooks = []
    for f in files:
        stat = f.stat()
        runbooks.append({
            "name": f.name,
            "size": stat.st_size,
            "modified": int(stat.st_mtime),
        })

    return {
        "files":  [f.name for f in files],
        "runbooks": runbooks,
        "chunks": collection.count()
    }


@app.post("/runbooks/reload")
async def reload_runbooks():
    """Reload runbooks from disk into the vector store."""
    reload_rag_runbooks()
    return {
        "ok": True,
        "message": f"Runbooks reloaded ({collection.count()} chunks)"
    }


# ─── Webhook status ───────────────────────────────────────

@app.get("/webhook/status")
async def webhook_status():
    try:
        response = requests.get("http://localhost:8001/health", timeout=3)
        if response.status_code == 200:
            return {"status": "running"}
    except Exception:
        pass
    return {"status": "offline"}


# ─── Health ───────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
