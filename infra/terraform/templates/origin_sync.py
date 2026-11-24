import os
import boto3

ec2 = boto3.client("ec2")
cf = boto3.client("cloudfront")


def handler(event, context):
    instance_id = os.environ["INSTANCE_ID"]
    dist_id = os.environ["DISTRIBUTION_ID"]
    origin_id = os.environ.get("ORIGIN_ID", "ec2-backend")

    resp = ec2.describe_instances(InstanceIds=[instance_id])
    inst = resp["Reservations"][0]["Instances"][0]
    dns = inst.get("PublicDnsName") or ""
    if not dns:
        return {"status": "no_public_dns", "instance_id": instance_id}

    cfg_resp = cf.get_distribution_config(Id=dist_id)
    etag = cfg_resp["ETag"]
    config = cfg_resp["DistributionConfig"]

    changed = False
    for origin in config["Origins"]["Items"]:
        if origin["Id"] == origin_id and origin["DomainName"] != dns:
            origin["DomainName"] = dns
            changed = True
            break

    if not changed:
        return {"status": "unchanged", "domain": dns}

    cf.update_distribution(Id=dist_id, IfMatch=etag, DistributionConfig=config)
    return {"status": "updated", "domain": dns}
