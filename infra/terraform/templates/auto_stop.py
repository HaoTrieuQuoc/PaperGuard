import os
import boto3

ec2 = boto3.client("ec2")


def handler(event, context):
    instance_id = os.environ["INSTANCE_ID"]
    resp = ec2.describe_instances(InstanceIds=[instance_id])
    state = resp["Reservations"][0]["Instances"][0]["State"]["Name"]
    if state == "running":
        ec2.stop_instances(InstanceIds=[instance_id])
        return {"status": "stopping", "instance_id": instance_id}
    return {"status": f"ignored ({state})", "instance_id": instance_id}
