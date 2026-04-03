# bot.py
import json
import os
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
        When a user asks about pods or deployments, use your tools to fetch real data before answering.
        Always explain what you found and what it means. Suggest fixes when you spot problems."""
    }
]

load_runbooks()

def run_tool(tool_name: str, tool_args: dict) -> str:
    """Execute a tool and return the result as a string."""
    print(f"\n  [Tool call: {tool_name}({tool_args})]")  # visible in terminal so you can see it happening
    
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

    print(f"\n  [Tool result: {result}]")
    return json.dumps(result)


def run_startup_preflight() -> None:
    print("[Preflight] Checking Kubernetes API connectivity...")
    probe = list_namespaces()
    if probe.get("error"):
        print(f"[Preflight] Kubernetes unavailable: {probe}")
    else:
        total = len(probe.get("namespaces", []))
        print(f"[Preflight] Kubernetes connected. namespaces={total}")


def chat(user_message: str) -> str:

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
        return (
            "Groq authentication failed (401 invalid API key). "
            "Update GROQ_API_KEY in .env with a valid key and restart the container."
        )
    except APIConnectionError as exc:
        return f"Unable to reach Groq API. Check network/DNS settings. Details: {exc}"
    except APIError as exc:
        return f"Groq API error: {exc}"

    message = response.choices[0].message

    while message.tool_calls:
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

            if tool_name not in TOOL_MAP:
                print(f"\n  [Unknown tool requested: {tool_name} — skipping]")
                conversation_history.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps({"error": f"Tool '{tool_name}' does not exist. Available tools: {list(TOOL_MAP.keys())}"})
                })
                continue

            tool_args = json.loads(tool_call.function.arguments)
            tool_result = run_tool(tool_name, tool_args)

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
            return (
                "Groq authentication failed (401 invalid API key). "
                "Update GROQ_API_KEY in .env with a valid key and restart the container."
            )
        except APIConnectionError as exc:
            return f"Unable to reach Groq API. Check network/DNS settings. Details: {exc}"
        except APIError as exc:
            return f"Groq API error: {exc}"

        message = response.choices[0].message

    final_reply = message.content
    conversation_history.append({
        "role": "assistant",
        "content": final_reply
    })

    return final_reply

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
        reply = chat(user_input)
        print(f"\nAssistant: {reply}\n")


if __name__ == "__main__":
    run_cli()