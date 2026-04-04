# api.py
import os
import json
import sys
from pathlib import Path
from typing import Any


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
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

load_dotenv()

from bot import chat, conversation_history
from tools import list_pods, list_namespaces, get_pod_status, configure_kubernetes_from_file
from aws_tools import list_ec2_instances, get_cloudwatch_alarms, configure_aws_runtime
from jenkins_tools import list_jobs, get_failed_builds, configure_jenkins_runtime
from rag import load_runbooks, reload_runbooks as reload_rag_runbooks, collection
from runtime_config import RUNTIME_CONFIG

app = FastAPI()

# ─── CORS Configuration ──────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite dev server
        "http://localhost:3000",  # Alternative dev port
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
    """Chat endpoint — returns structured response: {reply, steps, meta}."""
    try:
        response = chat(req.message)
        return JSONResponse(content=jsonable_encoder(response))
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={
                "reply": f"Chat processing error: {exc}",
                "steps": [],
                "meta": {"source": "system", "service": None}
            },
        )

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


class AwsCredentials(BaseModel):
    aws_access_key: str = ""
    aws_secret_key: str = ""
    region: str = ""


class KubernetesCredentialsResponse(BaseModel):
    status: str
    kubernetes: dict[str, Any]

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

    configure_jenkins_runtime(creds.jenkins_url, creds.jenkins_user, creds.jenkins_token)

    return {
        "status": "saved",
        "jenkins": {
            "url": RUNTIME_CONFIG["jenkins"]["url"],
            "user": RUNTIME_CONFIG["jenkins"]["user"],
        },
    }

@app.get("/credentials")
async def get_credentials():
    """Return current credentials — mask the token."""
    return {
        "jenkins_url":   RUNTIME_CONFIG["jenkins"]["url"] or os.getenv("JENKINS_URL", ""),
        "jenkins_user":  RUNTIME_CONFIG["jenkins"]["user"] or os.getenv("JENKINS_USER", ""),
        "jenkins_token": "***" if (RUNTIME_CONFIG["jenkins"]["token"] or os.getenv("JENKINS_TOKEN")) else "",
    }


@app.post("/credentials/aws")
async def save_aws_credentials(creds: AwsCredentials):
    """Save AWS credentials and reinitialize AWS runtime configuration."""
    if creds.aws_access_key:
        set_key(ENV_FILE, "AWS_ACCESS_KEY_ID", creds.aws_access_key)
        os.environ["AWS_ACCESS_KEY_ID"] = creds.aws_access_key
    if creds.aws_secret_key:
        set_key(ENV_FILE, "AWS_SECRET_ACCESS_KEY", creds.aws_secret_key)
        os.environ["AWS_SECRET_ACCESS_KEY"] = creds.aws_secret_key
    if creds.region:
        set_key(ENV_FILE, "AWS_REGION", creds.region)
        os.environ["AWS_REGION"] = creds.region

    load_dotenv(override=True)
    runtime_result = configure_aws_runtime(
        creds.aws_access_key,
        creds.aws_secret_key,
        creds.region,
    )

    return {
        "status": "saved",
        "aws": runtime_result,
    }


@app.post("/credentials/kubernetes")
async def save_kubernetes_credentials(kubeconfig: UploadFile = File(...)):
    """Accept kubeconfig upload, save temporarily, and reinitialize Kubernetes clients."""
    configs_dir = Path("configs")
    configs_dir.mkdir(exist_ok=True)

    kubeconfig_path = configs_dir / "kubeconfig.yaml"
    data = await kubeconfig.read()
    kubeconfig_path.write_bytes(data)

    os.environ["KUBECONFIG"] = str(kubeconfig_path)
    set_key(ENV_FILE, "KUBECONFIG", str(kubeconfig_path))

    result = configure_kubernetes_from_file(str(kubeconfig_path))
    if isinstance(result, dict) and result.get("error"):
        return JSONResponse(status_code=400, content={"status": "error", "message": result})

    return {
        "status": "saved",
        "kubernetes": result,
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
    def check_connection(check_fn):
        try:
            result = check_fn()
            if isinstance(result, dict) and result.get("error"):
                return "disconnected", result
            return "connected", result
        except Exception as exc:
            return "disconnected", {"error": str(exc)}

    jenkins_status, jobs = check_connection(list_jobs)
    kubernetes_status, namespaces = check_connection(list_namespaces)
    aws_status, instances = check_connection(list_ec2_instances)

    pods = {"pods": []}
    alarms = {"count": 0}
    failed = {"count": 0}

    if kubernetes_status == "connected":
        try:
            pods = list_pods("default")
        except Exception as exc:
            pods = {"error": str(exc), "pods": []}

    if jenkins_status == "connected":
        try:
            failed = get_failed_builds()
        except Exception as exc:
            failed = {"error": str(exc), "count": 0}

    if aws_status == "connected":
        try:
            alarms = get_cloudwatch_alarms()
        except Exception as exc:
            alarms = {"error": str(exc), "count": 0}

    pod_items = pods.get("pods", []) if isinstance(pods, dict) else []
    namespace_items = namespaces.get("namespaces", []) if isinstance(namespaces, dict) else []
    job_count = jobs.get("count", 0) if isinstance(jobs, dict) else 0
    failing_count = failed.get("count", 0) if isinstance(failed, dict) else 0
    instance_count = instances.get("count", 0) if isinstance(instances, dict) else 0
    alarm_count = alarms.get("count", 0) if isinstance(alarms, dict) else 0

    return {
        "jenkins": jenkins_status,
        "kubernetes": kubernetes_status,
        "aws": aws_status,
        "details": {
            "kubernetes": {
                "connected": kubernetes_status == "connected",
                "namespace_count": len(namespace_items),
                "pod_count": len(pod_items),
                "pods_with_restarts": len([
                    p for p in pod_items
                    if p.get("restarts", 0) > 0
                ]),
            },
            "aws": {
                "connected": aws_status == "connected",
                "instance_count": instance_count,
                "alarm_count": alarm_count,
            },
            "jenkins": {
                "connected": jenkins_status == "connected",
                "job_count": job_count,
                "failing_count": failing_count,
            },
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
    """List runbooks with filename and chunk counts only (no content)."""
    runbooks_dir = Path("runbooks")
    files = list(runbooks_dir.glob("*.md")) if runbooks_dir.exists() else []

    chunk_counts: dict[str, int] = {f.name: 0 for f in files}

    # Only fetch metadata from vector store; never expose document text.
    try:
        metadata_rows = collection.get(include=["metadatas"]).get("metadatas", [])
        for meta in metadata_rows:
            if isinstance(meta, dict):
                source = meta.get("source")
                if isinstance(source, str):
                    chunk_counts[source] = chunk_counts.get(source, 0) + 1
    except Exception:
        pass

    return {
        "runbooks": [
            {"filename": filename, "chunks": chunk_counts.get(filename, 0)}
            for filename in sorted(chunk_counts.keys())
        ]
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
