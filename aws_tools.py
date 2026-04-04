# aws_tools.py
import boto3
import os
from datetime import datetime, timedelta
from runtime_config import RUNTIME_CONFIG, update_aws


def configure_aws_runtime(access_key: str, secret_key: str, region: str) -> dict:
    """Configure AWS credentials/region at runtime without server restart."""
    return update_aws(access_key, secret_key, region)

def _aws_client(service_name: str):
    region = RUNTIME_CONFIG["aws"]["region"] or os.getenv("AWS_REGION", "").strip() or None
    access_key = RUNTIME_CONFIG["aws"]["access_key"] or os.getenv("AWS_ACCESS_KEY_ID", "").strip() or None
    secret_key = RUNTIME_CONFIG["aws"]["secret_key"] or os.getenv("AWS_SECRET_ACCESS_KEY", "").strip() or None

    return boto3.client(
        service_name,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )


def list_ec2_instances(state: str = "running") -> dict:
    """List EC2 instances filtered by state."""
    try:
        ec2 = _aws_client("ec2")
        response = ec2.describe_instances(
            Filters=[{"Name": "instance-state-name", "Values": [state]}]
        )

        instances = []
        for reservation in response["Reservations"]:
            for inst in reservation["Instances"]:
                # Get the Name tag if it exists
                name = "unnamed"
                for tag in inst.get("Tags", []):
                    if tag["Key"] == "Name":
                        name = tag["Value"]

                instances.append({
                    "id":           inst["InstanceId"],
                    "name":         name,
                    "type":         inst["InstanceType"],
                    "state":        inst["State"]["Name"],
                    "private_ip":   inst.get("PrivateIpAddress", "N/A"),
                    "public_ip":    inst.get("PublicIpAddress", "N/A"),
                    "launch_time":  str(inst["LaunchTime"]),
                    "az":           inst["Placement"]["AvailabilityZone"],
                })

        return {"instances": instances, "count": len(instances)}

    except Exception as e:
        return {"error": str(e)}


def get_ec2_cpu(instance_id: str, hours: int = 1) -> dict:
    """Get average CPU utilization of an EC2 instance for the last N hours."""
    try:
        cw = _aws_client("cloudwatch")
        end   = datetime.utcnow()
        start = end - timedelta(hours=hours)

        response = cw.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="CPUUtilization",
            Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
            StartTime=start,
            EndTime=end,
            Period=300,   # 5 minute intervals
            Statistics=["Average", "Maximum"]
        )

        datapoints = sorted(response["Datapoints"], key=lambda x: x["Timestamp"])

        if not datapoints:
            return {"instance_id": instance_id, "message": "No CPU data found for this period"}

        avg_cpu = sum(d["Average"] for d in datapoints) / len(datapoints)
        max_cpu = max(d["Maximum"] for d in datapoints)

        return {
            "instance_id": instance_id,
            "period_hours": hours,
            "average_cpu": round(avg_cpu, 2),
            "peak_cpu":    round(max_cpu, 2),
            "datapoints":  len(datapoints),
        }

    except Exception as e:
        return {"error": str(e)}


def get_cloudwatch_logs(log_group: str, hours: int = 1, filter_pattern: str = "") -> dict:
    """Fetch recent logs from a CloudWatch log group."""
    try:
        cw_logs = _aws_client("logs")
        end   = int(datetime.utcnow().timestamp() * 1000)
        start = int((datetime.utcnow() - timedelta(hours=hours)).timestamp() * 1000)

        kwargs = {
            "logGroupName":  log_group,
            "startTime":     start,
            "endTime":       end,
            "limit":         50,
        }

        if filter_pattern:
            kwargs["filterPattern"] = filter_pattern

        response = cw_logs.filter_log_events(**kwargs)

        logs = [
            {
                "timestamp": str(datetime.utcfromtimestamp(e["timestamp"] / 1000)),
                "message":   e["message"].strip()
            }
            for e in response.get("events", [])
        ]

        return {
            "log_group": log_group,
            "hours":     hours,
            "count":     len(logs),
            "logs":      logs
        }

    except Exception as e:
        return {"error": str(e)}


def list_ecs_services(cluster_name: str) -> dict:
    """List all ECS services in a cluster and their status."""
    try:
        ecs = _aws_client("ecs")
        # Get service ARNs
        arns = ecs.list_services(cluster=cluster_name)["serviceArns"]

        if not arns:
            return {"cluster": cluster_name, "services": []}

        # Get service details
        details = ecs.describe_services(
            cluster=cluster_name,
            services=arns
        )["services"]

        services = []
        for svc in details:
            services.append({
                "name":          svc["serviceName"],
                "status":        svc["status"],
                "desired":       svc["desiredCount"],
                "running":       svc["runningCount"],
                "pending":       svc["pendingCount"],
                "task_def":      svc["taskDefinition"].split("/")[-1],
            })

        return {"cluster": cluster_name, "services": services}

    except Exception as e:
        return {"error": str(e)}


def get_cloudwatch_alarms(state: str = "ALARM") -> dict:
    """Get CloudWatch alarms in a given state (ALARM, OK, INSUFFICIENT_DATA)."""
    try:
        cw = _aws_client("cloudwatch")
        response = cw.describe_alarms(StateValue=state)

        alarms = []
        for alarm in response["MetricAlarms"]:
            alarms.append({
                "name":        alarm["AlarmName"],
                "state":       alarm["StateValue"],
                "reason":      alarm["StateReason"],
                "metric":      alarm["MetricName"],
                "namespace":   alarm["Namespace"],
                "updated":     str(alarm["StateUpdatedTimestamp"]),
            })

        return {"state": state, "alarms": alarms, "count": len(alarms)}

    except Exception as e:
        return {"error": str(e)}