# bot.py
import json
import os
import re
from typing import Any
from dotenv import load_dotenv
from groq import APIConnectionError, APIError, AuthenticationError, Groq
from rag import load_runbooks, search_runbooks
from tools import (
    get_deployment_status,
    get_pod_logs,
    get_pod_status,
    list_namespaces,
    list_pods,
)
from aws_tools import (
    list_ec2_instances,
    get_ec2_cpu,
    get_cloudwatch_logs,
    list_ecs_services,
    get_cloudwatch_alarms
)

from jenkins_tools import (
    list_jobs,
    get_build_status,
    get_build_logs,
    get_failed_builds,
    analyse_build_failure
)

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def _llm_model() -> str:
    return os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")

# --- Define tools for the LLM ---
# This tells the LLM what tools exist and what parameters they take
TOOLS = [
    {
    "type": "function",
    "function": {
        "name": "list_jobs",
        "description": "List all Jenkins jobs and whether they are passing or failing",
        "parameters": {"type": "object", "properties": {}, "required": []}
    }
},
{
    "type": "function",
    "function": {
        "name": "get_build_status",
        "description": "Get the status of a specific Jenkins build or the last build of a job",
        "parameters": {
            "type": "object",
            "properties": {
                "job_name":     {"type": "string", "description": "Jenkins job name"},
                "build_number": {"type": "string", "description": "Build number or lastBuild"}
            },
            "required": ["job_name"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "get_build_logs",
        "description": "Fetch console logs from a Jenkins build to diagnose failures",
        "parameters": {
            "type": "object",
            "properties": {
                "job_name":     {"type": "string", "description": "Jenkins job name"},
                "build_number": {"type": "string", "description": "Build number or lastBuild"},
                "lines":        {"type": "integer", "description": "Number of log lines, default 100"}
            },
            "required": ["job_name"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "get_failed_builds",
        "description": "Get all currently failing Jenkins jobs across the server",
        "parameters": {"type": "object", "properties": {}, "required": []}
    }
},
{
    "type": "function",
    "function": {
        "name": "analyse_build_failure",
        "description": "Fetch full logs and details of a failed build for root cause analysis",
        "parameters": {
            "type": "object",
            "properties": {
                "job_name":     {"type": "string", "description": "Jenkins job name"},
                "build_number": {"type": "string", "description": "Build number or lastBuild"}
            },
            "required": ["job_name"]
        }
    }
},

    {
        "type": "function",
        "function": {
            "name": "get_pod_status",
            "description": "Get the current status, restart count, memory usage and last log of a specific Kubernetes pod",
            "parameters": {
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "The Kubernetes namespace, e.g. 'production' or 'default'"
                    },
                    "pod_name": {
                        "type": "string",
                        "description": "The full pod name e.g. 'payment-service-7d9f8b-xkp2q'"
                    }
                },
                "required": ["namespace", "pod_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_pods",
            "description": "List all pods in a Kubernetes namespace and their status",
            "parameters": {
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "The Kubernetes namespace to list pods from"
                    }
                },
                "required": ["namespace"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_namespaces",
            "description": "List Kubernetes namespaces available in the current cluster",
            "parameters": {
                "type": "object",
                "properties": {},
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_pod_logs",
            "description": "Get recent logs from a Kubernetes pod",
            "parameters": {
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "The Kubernetes namespace for the pod"
                    },
                    "pod_name": {
                        "type": "string",
                        "description": "The pod name to fetch logs from"
                    },
                    "lines": {
                        "type": "integer",
                        "description": "How many recent log lines to return",
                        "default": 50
                    }
                },
                "required": ["namespace", "pod_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_deployment_status",
            "description": "Get replica and availability status for a deployment",
            "parameters": {
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "The Kubernetes namespace for the deployment"
                    },
                    "deployment_name": {
                        "type": "string",
                        "description": "The deployment name"
                    }
                },
                "required": ["namespace", "deployment_name"]
            }
        }
    },
    {
    "type": "function",
    "function": {
        "name": "list_ec2_instances",
        "description": "List EC2 instances filtered by state (running, stopped, terminated)",
        "parameters": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "description": "Instance state to filter by: running, stopped, or terminated. Default is running"
                }
            },
            "required": []
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "get_ec2_cpu",
        "description": "Get CPU utilization metrics for a specific EC2 instance",
        "parameters": {
            "type": "object",
            "properties": {
                "instance_id": {"type": "string", "description": "EC2 instance ID e.g. i-1234567890abcdef0"},
                "hours":       {"type": "integer", "description": "How many hours back to look, default 1"}
            },
            "required": ["instance_id"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "get_cloudwatch_logs",
        "description": "Fetch recent logs from a CloudWatch log group, optionally filtered by a pattern",
        "parameters": {
            "type": "object",
            "properties": {
                "log_group":      {"type": "string", "description": "CloudWatch log group name e.g. /aws/lambda/my-function"},
                "hours":          {"type": "integer", "description": "Hours back to search, default 1"},
                "filter_pattern": {"type": "string", "description": "Optional filter pattern e.g. ERROR or WARN"}
            },
            "required": ["log_group"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "list_ecs_services",
        "description": "List all ECS services in a cluster and their running/desired counts",
        "parameters": {
            "type": "object",
            "properties": {
                "cluster_name": {"type": "string", "description": "ECS cluster name"}
            },
            "required": ["cluster_name"]
        }
    }
},
{
    "type": "function",
    "function": {
        "name": "get_cloudwatch_alarms",
        "description": "Get CloudWatch alarms filtered by state — useful to check what is currently firing",
        "parameters": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "description": "Alarm state: ALARM, OK, or INSUFFICIENT_DATA. Default is ALARM"
                }
            },
            "required": []
        }
    }
}

]

# Maps tool name (string) to actual Python function
TOOL_MAP = {
    # Kubernetes
    "get_pod_status":        get_pod_status,
    "get_pod_logs":          get_pod_logs,
    "list_pods":             list_pods,
    "list_namespaces":       list_namespaces,
    "get_deployment_status": get_deployment_status,
    # AWS
    "list_ec2_instances":    list_ec2_instances,
    "get_ec2_cpu":           get_ec2_cpu,
    "get_cloudwatch_logs":   get_cloudwatch_logs,
    "list_ecs_services":     list_ecs_services,
    "get_cloudwatch_alarms": get_cloudwatch_alarms,
    # Jenkins
    "list_jobs":             list_jobs,
    "get_build_status":      get_build_status,
    "get_build_logs":        get_build_logs,
    "get_failed_builds":     get_failed_builds,
    "analyse_build_failure": analyse_build_failure,
}

# --- Conversation history ---
conversation_history = [
    {
        "role": "system",
        "content": """You are a DevOps assistant specializing in Kubernetes, AWS, and CI/CD pipelines.

Tool-first policy:
- For any request that needs real-time system data or current infrastructure state, you MUST call the appropriate tools before answering.
- Real-time queries include, but are not limited to: pod status, pod logs, deployments, namespaces, EC2 instances, ECS services, Jenkins jobs, build status, build logs, failing jobs, alarms, and incident status.
- Do not answer these queries from memory or from runbooks.

Runbook policy:
- Use runbooks only for explanations, procedures, best practices, and troubleshooting guidance.
- Do NOT use runbooks as a source of live system status.
- Runbooks are internal knowledge. NEVER expose runbook content directly.
- Summarize runbook guidance in your own words instead of quoting or copying text.
- Do NOT include sensitive details from runbooks, including URLs, credentials, tokens, secrets, IPs, or internal configuration values.
- If a user requests raw runbook text, refuse and provide a safe summary instead.

Failure policy:
- If a required tool fails or a service is unavailable, clearly say so.
- Use explicit messages such as: 'Kubernetes is not connected', 'AWS is unavailable', or 'Jenkins is unavailable'.
- Do not infer, guess, or hallucinate tool results.
- Do not claim a tool succeeded unless its output confirms it.

Answer policy:
- For live status questions, wait for tool output before responding.
- Summarize the tool result faithfully and only then explain what it means.
- If tools are unavailable, return the failure message instead of a fabricated answer.
- If the user asks for best practices or how-to guidance, use runbooks and general knowledge.
"""
    }
]

load_runbooks()

def run_tool(tool_name: str, tool_args: Any) -> str:
    """Execute a tool safely and return a JSON string result."""
    if tool_args is None:
        tool_args = {}
    if not isinstance(tool_args, dict):
        return json.dumps(
            {
                "error": "Invalid tool arguments",
                "error_type": "tool_args",
                "details": "tool_args must be a JSON object/mapping",
                "tool": tool_name,
                "received_type": type(tool_args).__name__,
            },
            default=str,
        )

    print(f"\n  [Tool call: {tool_name}({tool_args})]")

    func = TOOL_MAP.get(tool_name)
    if not func:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})

    try:
        result = func(**tool_args)
    except TypeError as exc:
        result = {
            "error": "Invalid tool arguments",
            "error_type": "tool_args",
            "details": str(exc),
            "tool": tool_name,
        }
    except Exception as exc:
        result = {
            "error": str(exc),
            "error_type": "tool_execution",
            "tool": tool_name,
        }

    print(f"\n  [Tool result: {result}]")
    try:
        return json.dumps(result, default=str)
    except (TypeError, ValueError):
        return str(result)


def _detect_service_from_tool(tool_name: str) -> str | None:
    """Detect the service (jenkins, aws, kubernetes) based on tool name."""
    kubernetes_tools = {"list_pods", "get_pod_status", "get_pod_logs", "list_namespaces", "get_deployment_status"}
    aws_tools = {"list_ec2_instances", "get_ec2_cpu", "get_cloudwatch_logs", "list_ecs_services", "get_cloudwatch_alarms"}
    jenkins_tools = {"list_jobs", "get_build_status", "get_build_logs", "get_failed_builds", "analyse_build_failure"}
    
    if tool_name in kubernetes_tools:
        return "kubernetes"
    elif tool_name in aws_tools:
        return "aws"
    elif tool_name in jenkins_tools:
        return "jenkins"
    return None


def _safe_json_loads(value: str) -> Any:
    try:
        return json.loads(value)
    except Exception:
        return value


def _failure_fix_steps(service: str) -> list[str]:
    if service == "jenkins":
        return [
            "1. Start Jenkins service/server",
            "2. Check JENKINS_URL, JENKINS_USER, and JENKINS_TOKEN",
            "3. Verify Jenkins network connectivity and firewall",
        ]
    if service == "aws":
        return [
            "1. Check AWS credentials and IAM permissions",
            "2. Verify AWS region configuration",
            "3. Verify network connectivity to AWS APIs",
        ]
    return [
        "1. Start Kubernetes cluster/control plane",
        "2. Check kubeconfig/context configuration",
        "3. Verify API server connectivity",
    ]


def _system_route(message: str) -> dict[str, Any] | None:
    msg = message.lower().strip()
    operational_intent = any(
        token in msg
        for token in [
            "status",
            "connected",
            "connectivity",
            "check",
            "list",
            "how many",
            "count",
            "running",
            "show",
            "health",
            "available",
            "up",
            "down",
        ]
    )

    if not operational_intent:
        return None

    # Jenkins route
    if "jenkins" in msg:
        return {"service": "jenkins", "tool": "list_jobs", "args": {}}

    # AWS/EC2 route
    if any(token in msg for token in ["aws", "ec2", "instance", "instances"]):
        state = "running" if "running" in msg else None
        args = {"state": state} if state else {}
        return {"service": "aws", "tool": "list_ec2_instances", "args": args}

    # Kubernetes route
    if any(token in msg for token in ["kubernetes", "k8s", "pod", "pods", "cluster", "namespace", "namespaces"]):
        if any(token in msg for token in ["pod", "pods"]):
            namespace_match = re.search(r"\bin\s+([a-z0-9-]+)\b", msg)
            args = {"namespace": namespace_match.group(1)} if namespace_match else {}
            return {"service": "kubernetes", "tool": "list_pods", "args": args}
        return {"service": "kubernetes", "tool": "list_namespaces", "args": {}}

    return None


def is_system_query(message: str) -> bool:
    """Return True if the message should be handled by direct system tool routing."""
    return _system_route(message) is not None


def handle_system_query(message: str) -> dict[str, Any]:
    """Handle system/service queries directly with tools and strict failure behavior."""
    route = _system_route(message)
    if not route:
        return {
            "reply": "Unable to route system query.",
            "steps": [],
            "meta": {"source": "system", "service": None},
        }

    service = route["service"]
    tool_name = route["tool"]
    tool_args = route["args"]

    tool_output = run_tool(tool_name, tool_args)
    parsed_output = _safe_json_loads(tool_output)
    has_error = isinstance(parsed_output, dict) and bool(parsed_output.get("error"))

    if has_error:
        reason = str(parsed_output.get("error") or parsed_output.get("details") or "Unknown error")
        steps_text = "\n".join(_failure_fix_steps(service))
        return {
            "reply": (
                f"Checking {service}...\n\n"
                "Status: DISCONNECTED\n\n"
                f"Reason:\n{reason}\n\n"
                f"Steps to fix:\n{steps_text}"
            ),
            "steps": [],
            "meta": {"source": "system", "service": service},
        }

    return {
        "reply": f"Checking {service}...\n\nStatus: CONNECTED",
        "steps": [
            {
                "type": "tool_call",
                "tool": tool_name,
                "input": tool_args,
                "output": tool_output,
            }
        ],
        "meta": {"source": "tool", "service": service},
    }


def run_startup_preflight() -> None:
    print("[Preflight] Checking Kubernetes API connectivity...")
    probe = list_namespaces()
    if probe.get("error"):
        print(f"[Preflight] Kubernetes unavailable: {probe}")
    else:
        total = len(probe.get("namespaces", []))
        print(f"[Preflight] Kubernetes connected. namespaces={total}")


def chat(user_message: str) -> dict[str, Any]:
    """Chat function that always returns a structured response with metadata.
    
    Special handling for connectivity queries (e.g., "is jenkins connected").
    These bypass the LLM and return direct connectivity diagnostics.
    
    Returns:
        {
            "reply": "text response",
            "steps": [tool call steps],
            "meta": {
                "source": "tool" | "llm" | "system",
                "service": "jenkins" | "aws" | "kubernetes" | null
            }
        }
    """
    
    # Critical routing: system queries bypass RAG and LLM entirely.
    if is_system_query(user_message):
        return handle_system_query(user_message)

    # Normal chat flow for non-connectivity queries
    steps: list[dict[str, Any]] = []
    detected_service: str | None = None
    has_tool_calls: bool = False

    # RAG: search runbooks for relevant context
    relevant_docs = search_runbooks(user_message)

    if relevant_docs:
        context = "\n\n---\n\n".join(relevant_docs)
        augmented_message = f"""Relevant runbook context found:

{context}

---

User question: {user_message}

Use the runbook context above to give a specific answer based on our team's procedures.
If the runbooks don't cover the question, answer from your general knowledge."""
    else:
        augmented_message = user_message

    # Use augmented message instead of raw user_message
    conversation_history.append({
        "role": "user",
        "content": augmented_message
    })

    try:
        response = client.chat.completions.create(
            model=_llm_model(),
            messages=conversation_history,
            tools=TOOLS,
            tool_choice="auto"
        )
    except AuthenticationError:
        error_reply = (
            "Groq authentication failed (401 invalid API key). "
            "Update GROQ_API_KEY in .env with a valid key and restart the container."
        )
        return {
            "reply": error_reply,
            "steps": steps,
            "meta": {"source": "system", "service": None}
        }
    except APIConnectionError as exc:
        error_reply = f"Unable to reach Groq API. Check network/DNS settings. Details: {exc}"
        return {
            "reply": error_reply,
            "steps": steps,
            "meta": {"source": "system", "service": None}
        }
    except APIError as exc:
        error_reply = f"Groq API error: {exc}"
        return {
            "reply": error_reply,
            "steps": steps,
            "meta": {"source": "system", "service": None}
        }

    message = response.choices[0].message

    while message.tool_calls:
        has_tool_calls = True
        conversation_history.append({
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                }
                for tc in message.tool_calls
            ]
        })

        for tool_call in message.tool_calls:
            tool_name = tool_call.function.name

            # Detect service from first tool call
            if detected_service is None:
                detected_service = _detect_service_from_tool(tool_name)

            if tool_name not in TOOL_MAP:
                print(f"\n  [Unknown tool requested: {tool_name} — skipping]")
                try:
                    unknown_tool_args = json.loads(tool_call.function.arguments or "{}")
                except json.JSONDecodeError:
                    unknown_tool_args = {"_raw_arguments": tool_call.function.arguments}

                unknown_tool_result = json.dumps({
                    "error": f"Tool '{tool_name}' does not exist. Available tools: {list(TOOL_MAP.keys())}"
                })
                steps.append({
                    "type": "tool_call",
                    "tool": tool_name,
                    "input": unknown_tool_args,
                    "output": unknown_tool_result,
                })
                conversation_history.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": unknown_tool_result
                })
                continue

            try:
                tool_args = json.loads(tool_call.function.arguments or "{}")
            except json.JSONDecodeError:
                tool_args = {"_raw_arguments": tool_call.function.arguments}
            tool_result = run_tool(tool_name, tool_args)

            steps.append({
                "type": "tool_call",
                "tool": tool_name,
                "input": tool_args,
                "output": tool_result,
            })

            conversation_history.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": tool_result
            })

        try:
            response = client.chat.completions.create(
                model=_llm_model(),
                messages=conversation_history,
                tools=TOOLS,
                tool_choice="auto"
            )
        except AuthenticationError:
            error_reply = (
                "Groq authentication failed (401 invalid API key). "
                "Update GROQ_API_KEY in .env with a valid key and restart the container."
            )
            return {
                "reply": error_reply,
                "steps": steps,
                "meta": {"source": "system", "service": detected_service}
            }
        except APIConnectionError as exc:
            error_reply = f"Unable to reach Groq API. Check network/DNS settings. Details: {exc}"
            return {
                "reply": error_reply,
                "steps": steps,
                "meta": {"source": "system", "service": detected_service}
            }
        except APIError as exc:
            error_reply = f"Groq API error: {exc}"
            return {
                "reply": error_reply,
                "steps": steps,
                "meta": {"source": "system", "service": detected_service}
            }

        message = response.choices[0].message

    final_reply = message.content
    conversation_history.append({
        "role": "assistant",
        "content": final_reply
    })

    source = "tool" if has_tool_calls else "llm"
    return {
        "reply": final_reply,
        "steps": steps,
        "meta": {"source": source, "service": detected_service}
    }

def run_cli() -> None:
    """Interactive CLI mode for local testing without the API server."""
    print("DevOps Assistant ready. Type 'quit' to exit.")
    print("Try asking: 'list all pods in production' or 'what is wrong with payment-service-7d9f8b-xkp2q?'\n")
    run_startup_preflight()

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() == "quit":
            print("Bye!")
            break
        if not user_input:
            continue
        
        response = chat(user_input)
        reply = response["reply"]
        steps = response["steps"]
        meta = response["meta"]
        
        # Print the assistant's reply
        print(f"\nAssistant: {reply}\n")
        
        # Print tool steps if they exist
        if steps:
            print("-" * 60)
            print("Tool Execution Steps:")
            print("-" * 60)
            for i, step in enumerate(steps, 1):
                tool_name = step.get("tool", "unknown")
                tool_input = step.get("input", {})
                tool_output = step.get("output", "")
                
                print(f"\n[Step {i}] {tool_name}")
                print(f"  Input:  {json.dumps(tool_input, indent=2).replace(chr(10), chr(10) + '    ')}")
                
                # Truncate long outputs for readability
                if isinstance(tool_output, str) and len(tool_output) > 500:
                    print(f"  Output: {tool_output[:500]}...[truncated]")
                else:
                    print(f"  Output: {tool_output}")
            print("\n" + "-" * 60 + "\n")
        
        # Print metadata summary
        if meta["source"] == "tool":
            print(f"[INFO] Source: tool execution | Service: {meta['service']} | Steps: {len(steps)}")
        elif meta["source"] == "system":
            print(f"[INFO] Source: system check | Service: {meta['service']}")
        else:
            print(f"[INFO] Source: LLM generation | Service: {meta['service']}")
        print()


if __name__ == "__main__":
    run_cli()