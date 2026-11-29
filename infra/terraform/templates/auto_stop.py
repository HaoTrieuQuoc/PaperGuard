import os
import boto3

ec2 = boto3.client("ec2")


def handler(event, context):
    """Start or stop the backend EC2 on an EventBridge schedule.

    The schedule target passes {"action": "start"} or {"action": "stop"}; no action means stop.
    """
    instance_id = os.environ["INSTANCE_ID"]
    action = (event or {}).get("action", "stop")
    resp = ec2.describe_instances(InstanceIds=[instance_id])
    state = resp["Reservations"][0]["Instances"][0]["State"]["Name"]
    if action == "start":
        if state == "stopped":
            ec2.start_instances(InstanceIds=[instance_id])
            return {"status": "starting", "instance_id": instance_id}
        return {"status": f"ignored ({state})", "instance_id": instance_id}
    if state == "running":
        ec2.stop_instances(InstanceIds=[instance_id])
        return {"status": "stopping", "instance_id": instance_id}
    return {"status": f"ignored ({state})", "instance_id": instance_id}
