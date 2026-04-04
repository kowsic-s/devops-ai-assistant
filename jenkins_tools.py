# jenkins_tools.py
import os
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
from runtime_config import RUNTIME_CONFIG, build_jenkins_auth, update_jenkins

load_dotenv()

auth: HTTPBasicAuth | None = None

def _jenkins_config() -> tuple[str, HTTPBasicAuth]:
    return build_jenkins_auth()


def configure_jenkins_runtime(url: str, user: str, token: str) -> dict:
    """Update Jenkins runtime credentials without restarting the server."""
    global auth
    configured = update_jenkins(url, user, token)
    auth = HTTPBasicAuth(configured["user"] or "admin", configured["token"] or "")
    return {
        "status": "configured",
        "jenkins": {
            "url": configured["url"],
            "user": configured["user"],
        },
    }


def _get(path: str) -> dict:
    """Authenticated GET to Jenkins API."""
    try:
        jenkins_url, auth = _jenkins_config()
        # Enable TLS verification; support custom CA via JENKINS_CA_BUNDLE env var
        verify = os.getenv("JENKINS_CA_BUNDLE", True)
        response = requests.get(
            f"{jenkins_url}{path}",
            auth=auth,
            timeout=10,
            verify=verify
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"error": str(e)}


def list_jobs() -> dict:
    """List all Jenkins jobs and their current status."""
    data = _get("/api/json?tree=jobs[name,color,url]")
    if "error" in data:
        return data

    jobs = []
    for job in data.get("jobs", []):
        color = job.get("color", "")
        if "red"      in color: status = "failing"
        elif "blue"   in color: status = "passing"
        elif "yellow" in color: status = "unstable"
        elif "grey"   in color or "disabled" in color: status = "disabled"
        else: status = "unknown"

        jobs.append({
            "name":   job["name"],
            "status": status,
            "url":    job["url"],
        })

    return {"jobs": jobs, "count": len(jobs)}


def get_build_status(job_name: str, build_number: str = "lastBuild") -> dict:
    """Get status of a specific build or the last build."""
    data = _get(f"/job/{job_name}/{build_number}/api/json")
    if "error" in data:
        return data

    return {
        "job":      job_name,
        "build":    data.get("number"),
        "result":   data.get("result"),
        "duration": f"{data.get('duration', 0) // 1000}s",
        "url":      data.get("url"),
    }


def get_build_logs(job_name: str, build_number: str = "lastBuild", lines: int = 100) -> dict:
    """Fetch console log of a Jenkins build — key for failure analysis."""
    try:
        jenkins_url, auth = _jenkins_config()
        verify = os.getenv("JENKINS_CA_BUNDLE", True)
        response = requests.get(
            f"{jenkins_url}/job/{job_name}/{build_number}/consoleText",
            auth=auth,
            timeout=15,
            verify=verify
        )
        response.raise_for_status()

        all_lines  = response.text.splitlines()
        tail_lines = all_lines[-lines:]

        return {
            "job":         job_name,
            "build":       build_number,
            "total_lines": len(all_lines),
            "logs":        "\n".join(tail_lines),
        }
    except Exception as e:
        return {"error": str(e)}


def get_failed_builds() -> dict:
    """Get all currently failing jobs — good for daily health check."""
    jobs_data = list_jobs()
    if "error" in jobs_data:
        return jobs_data

    failing = [j for j in jobs_data["jobs"] if j["status"] == "failing"]

    results = []
    for job in failing:
        build = get_build_status(job["name"])
        results.append({
            "job":    job["name"],
            "build":  build.get("build"),
            "result": build.get("result"),
            "url":    build.get("url"),
        })

    return {"failing_jobs": results, "count": len(results)}


def analyse_build_failure(job_name: str, build_number: str = "lastBuild") -> dict:
    """Fetch full details and logs of a failed build for root cause analysis."""
    status = get_build_status(job_name, build_number)
    logs   = get_build_logs(job_name, build_number, lines=150)

    return {
        "job":    job_name,
        "build":  status.get("build"),
        "result": status.get("result"),
        "url":    status.get("url"),
        "logs":   logs.get("logs", "Could not fetch logs"),
    }