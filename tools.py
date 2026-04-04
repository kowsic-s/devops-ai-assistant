# tools.py
import os
from typing import Optional, Tuple

from kubernetes import client, config
from kubernetes.config.config_exception import ConfigException
from kubernetes.client.rest import ApiException
from runtime_config import RUNTIME_CONFIG, update_kubernetes

v1: Optional[client.CoreV1Api] = None
apps_v1: Optional[client.AppsV1Api] = None
_k8s_init_error: Optional[dict] = None
_k8s_config_source: Optional[str] = None


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _apply_runtime_overrides() -> None:
    override_server = os.getenv("KUBE_API_SERVER", "").strip()
    skip_tls = _parse_bool(os.getenv("KUBE_SKIP_TLS_VERIFY", "false"))

    if not override_server and not skip_tls:
        return

    cfg = client.Configuration.get_default_copy()
    if override_server:
        cfg.host = override_server
    if skip_tls:
        cfg.verify_ssl = False
    client.Configuration.set_default(cfg)


def _categorize_exception(exc: Exception) -> Tuple[str, str]:
    message = str(exc)
    lower_msg = message.lower()

    if isinstance(exc, ApiException):
        if exc.status == 401:
            return "auth", "Kubernetes authentication failed"
        if exc.status == 403:
            return "rbac", "Kubernetes RBAC denied this action"
        if exc.status == 404:
            return "not_found", "Requested Kubernetes resource was not found"
        if exc.status in (408, 504):
            return "timeout", "Kubernetes API request timed out"
        return "api", f"Kubernetes API error (HTTP {exc.status})"

    if "certificate verify failed" in lower_msg or "tls" in lower_msg:
        return "tls", "TLS handshake/verification failed"
    if "connection refused" in lower_msg:
        return "connectivity", "Connection refused by Kubernetes API endpoint"
    if "timed out" in lower_msg or "timeout" in lower_msg:
        return "timeout", "Network timeout reaching Kubernetes API endpoint"

    return "runtime", "Unexpected runtime error during Kubernetes operation"


def _error_response(action: str, exc: Exception) -> dict:
    error_type, summary = _categorize_exception(exc)
    return {
        "error": summary,
        "error_type": error_type,
        "action": action,
        "details": str(exc),
        "kube_config_source": _k8s_config_source,
    }


def _init_k8s_clients() -> Tuple[Optional[client.CoreV1Api], Optional[client.AppsV1Api], Optional[dict]]:
    global v1, apps_v1, _k8s_init_error, _k8s_config_source

    if v1 is not None and apps_v1 is not None:
        return v1, apps_v1, None

    if _k8s_init_error is not None:
        return None, None, _k8s_init_error

    kubeconfig_path = RUNTIME_CONFIG["kubernetes"]["kubeconfig_path"] or os.getenv("KUBECONFIG")
    kube_context = os.getenv("KUBE_CONTEXT") or None
    if kube_context is not None:
        kube_context = kube_context.strip() or None
    attempts = []

    try:
        if kubeconfig_path:
            config.load_kube_config(config_file=kubeconfig_path, context=kube_context)
            _k8s_config_source = f"kubeconfig:{kubeconfig_path}"
        else:
            config.load_kube_config(context=kube_context)
            _k8s_config_source = "kubeconfig:default"

        _apply_runtime_overrides()
        v1 = client.CoreV1Api()
        apps_v1 = client.AppsV1Api()
        return v1, apps_v1, None
    except Exception as exc:
        attempts.append(f"kubeconfig load failed: {exc}")

    try:
        config.load_incluster_config()
        _k8s_config_source = "incluster"
        _apply_runtime_overrides()
        v1 = client.CoreV1Api()
        apps_v1 = client.AppsV1Api()
        return v1, apps_v1, None
    except (ConfigException, Exception) as exc:
        attempts.append(f"in-cluster load failed: {exc}")

    _k8s_init_error = {
        "error": "Kubernetes client initialization failed",
        "error_type": "config",
        "action": "bootstrap",
        "details": " | ".join(attempts),
        "kube_config_source": _k8s_config_source,
        "hint": (
            "Ensure kubeconfig is mounted and reachable. For Docker Desktop + KIND, "
            "set KUBE_API_SERVER=https://host.docker.internal:<kind-port>."
        ),
    }
    return None, None, _k8s_init_error


def configure_kubernetes_from_file(file_path: str, context: Optional[str] = None) -> dict:
    """Load kubeconfig from file and refresh Kubernetes clients at runtime."""
    global v1, apps_v1, _k8s_init_error, _k8s_config_source

    try:
        update_kubernetes(file_path)
        config.load_kube_config(config_file=file_path, context=context)
        _apply_runtime_overrides()
        v1 = client.CoreV1Api()
        apps_v1 = client.AppsV1Api()
        _k8s_init_error = None
        _k8s_config_source = f"kubeconfig:{file_path}"
        os.environ["KUBECONFIG"] = file_path
        return {"status": "configured", "source": _k8s_config_source}
    except Exception as exc:
        v1 = None
        apps_v1 = None
        _k8s_init_error = {
            "error": "Kubernetes client initialization failed",
            "error_type": "config",
            "action": "configure_kubernetes_from_file",
            "details": str(exc),
            "kube_config_source": file_path,
        }
        return _k8s_init_error


def list_pods(namespace: str) -> dict:
    core_api, _, init_error = _init_k8s_clients()
    if init_error:
        return init_error

    try:
        pods = core_api.list_namespaced_pod(namespace=namespace)
        pod_list = []
        for pod in pods.items:
            restart_count = 0
            for cs in (pod.status.container_statuses or []):
                restart_count += cs.restart_count
            pod_list.append({
                "name": pod.metadata.name,
                "status": pod.status.phase,
                "restarts": restart_count,
                "node": pod.spec.node_name,
            })
        return {"namespace": namespace, "pods": pod_list}
    except Exception as e:
        return _error_response("list_pods", e)


def get_pod_status(namespace: str, pod_name: str) -> dict:
    core_api, _, init_error = _init_k8s_clients()
    if init_error:
        return init_error

    try:
        pod = core_api.read_namespaced_pod(name=pod_name, namespace=namespace)

        containers = []
        for cs in (pod.status.container_statuses or []):
            state = "unknown"
            reason = ""
            if cs.state.running:
                state = "running"
            elif cs.state.waiting:
                state = "waiting"
                reason = cs.state.waiting.reason or ""
            elif cs.state.terminated:
                state = "terminated"
                reason = cs.state.terminated.reason or ""

            containers.append({
                "name": cs.name,
                "state": state,
                "reason": reason,
                "restarts": cs.restart_count,
                "ready": cs.ready,
            })

        try:
            logs = core_api.read_namespaced_pod_log(
                name=pod_name,
                namespace=namespace,
                tail_lines=20
            )
        except Exception:
            logs = "Could not fetch logs"

        return {
            "pod_name": pod_name,
            "namespace": namespace,
            "phase": pod.status.phase,
            "containers": containers,
            "recent_logs": logs,
        }
    except Exception as e:
        return _error_response("get_pod_status", e)


def get_pod_logs(namespace: str, pod_name: str, lines: int = 50) -> dict:
    core_api, _, init_error = _init_k8s_clients()
    if init_error:
        return init_error

    try:
        logs = core_api.read_namespaced_pod_log(
            name=pod_name,
            namespace=namespace,
            tail_lines=lines
        )
        return {"pod_name": pod_name, "logs": logs}
    except Exception as e:
        return _error_response("get_pod_logs", e)


def list_namespaces() -> dict:
    core_api, _, init_error = _init_k8s_clients()
    if init_error:
        return init_error

    try:
        ns_list = core_api.list_namespace()
        names = [ns.metadata.name for ns in ns_list.items]
        return {"namespaces": names}
    except Exception as e:
        return _error_response("list_namespaces", e)


def get_deployment_status(namespace: str, deployment_name: str) -> dict:
    _, deployments_api, init_error = _init_k8s_clients()
    if init_error:
        return init_error

    try:
        dep = deployments_api.read_namespaced_deployment(
            name=deployment_name,
            namespace=namespace
        )
        return {
            "name": deployment_name,
            "namespace": namespace,
            "desired_replicas": dep.spec.replicas,
            "ready_replicas": dep.status.ready_replicas or 0,
            "available_replicas": dep.status.available_replicas or 0,
        }
    except Exception as e:
        return _error_response("get_deployment_status", e)