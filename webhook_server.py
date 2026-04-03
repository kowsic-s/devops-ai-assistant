# webhook_server.py
import os
import threading
from datetime import datetime
from fastapi import FastAPI, Request
from groq import Groq
from dotenv import load_dotenv
from jenkins_tools import analyse_build_failure

load_dotenv()

app    = FastAPI()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def _llm_model() -> str:
    return os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")


def analyse_with_llm(job_name: str, build_number: str, logs: str) -> str:
    """Send failure logs to LLM and get root cause analysis."""
    prompt = f"""A Jenkins build just failed. Analyse the logs and provide:
1. Root cause — what exactly failed and why
2. The specific error line that caused the failure
3. Fix — exact steps to resolve it
4. Prevention — how to stop this happening again

Job: {job_name}
Build: #{build_number}

Console logs:
{logs}"""

    response = client.chat.completions.create(
        model=_llm_model(),
        messages=[
            {
                "role": "system",
                "content": "You are a DevOps expert specialising in Jenkins CI/CD. Give concise, actionable analysis."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    )
    return response.choices[0].message.content


def process_failure(job_name: str, build_number: str):
    """Runs in background thread so webhook returns immediately to Jenkins."""
    print(f"\n{'='*60}")
    print(f"BUILD FAILURE DETECTED")
    print(f"Job:  {job_name}")
    print(f"Build: #{build_number}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")

    print("Fetching build logs from Jenkins...")
    data = analyse_build_failure(job_name, build_number)

    if "error" in data:
        print(f"Could not fetch logs: {data['error']}")
        return

    print("Sending logs to AI for analysis...")
    analysis = analyse_with_llm(job_name, build_number, data["logs"])

    print(f"\nAI ANALYSIS:")
    print(f"{'-'*60}")
    print(analysis)
    print(f"{'-'*60}")
    print(f"Build URL: {data.get('url', 'N/A')}")
    print(f"{'='*60}\n")


@app.post("/webhook/jenkins")
async def jenkins_webhook(request: Request):
    """Jenkins calls this endpoint when a build fails."""
    try:
        body = await request.json()
    except Exception:
        body = {}

    # Handle different Jenkins webhook payload formats
    job_name     = (body.get("name") or
                    body.get("job_name") or
                    body.get("displayName", "unknown"))

    build_number = str(body.get("number") or
                       body.get("build_number") or
                       body.get("buildNumber", "lastBuild"))

    result       = (body.get("result") or
                    body.get("build", {}).get("status", ""))

    print(f"Webhook received → job: {job_name} | build: #{build_number} | result: {result}")

    # Only analyse actual failures
    if result.upper() in ("FAILURE", "FAILED", "ERROR"):
        thread = threading.Thread(
            target=process_failure,
            args=(job_name, build_number),
            daemon=True
        )
        thread.start()
    else:
        print(f"Skipping — result '{result}' is not a failure")

    return {"status": "received", "job": job_name, "build": build_number}


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "service": "devops-bot-webhook"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)