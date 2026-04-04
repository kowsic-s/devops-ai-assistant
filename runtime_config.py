# runtime_config.py
from __future__ import annotations

import os
from requests.auth import HTTPBasicAuth

RUNTIME_CONFIG = {
    "aws": {
        "access_key": None,
        "secret_key": None,
        "region": None,
    },
    "kubernetes": {
        "kubeconfig_path": None,
    },
    "jenkins": {
        "url": None,
        "user": None,
        "token": None,
    },
}


def _env_or_none(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    return value or None


def bootstrap_from_env() -> None:
    """Seed runtime config from the current process environment."""
    RUNTIME_CONFIG["aws"]["access_key"] = _env_or_none("AWS_ACCESS_KEY_ID")
    RUNTIME_CONFIG["aws"]["secret_key"] = _env_or_none("AWS_SECRET_ACCESS_KEY")
    RUNTIME_CONFIG["aws"]["region"] = _env_or_none("AWS_REGION")

    RUNTIME_CONFIG["kubernetes"]["kubeconfig_path"] = _env_or_none("KUBECONFIG")

    RUNTIME_CONFIG["jenkins"]["url"] = _env_or_none("JENKINS_URL")
    RUNTIME_CONFIG["jenkins"]["user"] = _env_or_none("JENKINS_USER")
    RUNTIME_CONFIG["jenkins"]["token"] = _env_or_none("JENKINS_TOKEN")


def update_aws(access_key: str | None, secret_key: str | None, region: str | None) -> dict:
    RUNTIME_CONFIG["aws"]["access_key"] = (access_key or "").strip() or None
    RUNTIME_CONFIG["aws"]["secret_key"] = (secret_key or "").strip() or None
    RUNTIME_CONFIG["aws"]["region"] = (region or "").strip() or None
    return RUNTIME_CONFIG["aws"].copy()


def update_kubernetes(kubeconfig_path: str | None) -> dict:
    RUNTIME_CONFIG["kubernetes"]["kubeconfig_path"] = (kubeconfig_path or "").strip() or None
    return RUNTIME_CONFIG["kubernetes"].copy()


def update_jenkins(url: str | None, user: str | None, token: str | None) -> dict:
    RUNTIME_CONFIG["jenkins"]["url"] = (url or "").strip() or None
    RUNTIME_CONFIG["jenkins"]["user"] = (user or "").strip() or None
    RUNTIME_CONFIG["jenkins"]["token"] = (token or "").strip() or None
    return RUNTIME_CONFIG["jenkins"].copy()


def build_jenkins_auth() -> tuple[str, HTTPBasicAuth]:
    url = RUNTIME_CONFIG["jenkins"]["url"] or "http://localhost:8080"
    user = RUNTIME_CONFIG["jenkins"]["user"] or "admin"
    token = RUNTIME_CONFIG["jenkins"]["token"] or ""
    return url.rstrip("/"), HTTPBasicAuth(user, token)


bootstrap_from_env()
