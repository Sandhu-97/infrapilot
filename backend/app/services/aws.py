import boto3

from app.config import Settings


def ec2_client(settings: Settings):
    return boto3.client("ec2", region_name=settings.aws_region)


def describe_instances(settings: Settings, instance_ids) -> dict:
    instance_ids = list(instance_ids)
    if not instance_ids:
        return {}

    response = ec2_client(settings).describe_instances(InstanceIds=instance_ids)
    described = {}
    for reservation in response.get("Reservations", []):
        for item in reservation.get("Instances", []):
            described[item["InstanceId"]] = {
                "state": item["State"]["Name"],
                "public_ip": item.get("PublicIpAddress"),
                "private_ip": item.get("PrivateIpAddress"),
            }
    return described
