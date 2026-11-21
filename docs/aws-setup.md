# AWS runbook

Everything here is done once, by hand, before the app is started. The app never creates any of it. Replace every `<angle-bracket>` value with your own.

Costs are real. You are on the AWS Free plan with a credit balance: instances, EBS volumes and public IPv4 addresses are billed, and there is no free-tier-eligibility check in the app. Nothing warns you, and nothing stops instances for you.

There is no Puppet Server, no agent, no certificate authority and no Parameter Store secret. Configuration runs from the api container over SSH.

## 1. S3 state bucket

One bucket, in the region everything else runs in:

```
aws s3api create-bucket --bucket <state-bucket> --region <region> \
  --create-bucket-configuration LocationConstraint=<region>
aws s3api put-bucket-versioning --bucket <state-bucket> \
  --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket <state-bucket> \
  --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
```

Each group writes to `groups/<group_id>/terraform.tfstate`.

## 2. Identity the app uses

The app runs on your machine, so its credentials come from `~/.aws` mounted read-only into the api container. Create a dedicated IAM user and export its keys into that profile.

The identity needs EC2 and the state bucket, and nothing else:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ManageGroupInstances",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeImages",
        "ec2:DescribeSecurityGroups",
        "ec2:RunInstances",
        "ec2:TerminateInstances",
        "ec2:CreateSecurityGroup",
        "ec2:DeleteSecurityGroup",
        "ec2:AuthorizeSecurityGroupIngress",
        "ec2:RevokeSecurityGroupIngress",
        "ec2:CreateTags"
      ],
      "Resource": "*"
    },
    {
      "Sid": "TerraformState",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
      "Resource": ["arn:aws:s3:::<state-bucket>", "arn:aws:s3:::<state-bucket>/*"]
    }
  ]
}
```

No `ssm:*`, no `iam:PassRole`, and no IAM role for the instances.

## 3. Key pair

Ansible reaches every instance over SSH, so a key pair is required — not optional.

```
aws ec2 create-key-pair --key-name <key-pair> --region <region> \
  --query KeyMaterial --output text > ~/.ssh/<key-pair>.pem
```

On Linux or macOS, `chmod 600 ~/.ssh/<key-pair>.pem`. On Windows the container entrypoint copies the key to `/tmp/infrapilot-key` and sets `0600` itself, because Docker bind-mounts files with permissive modes and `ssh` refuses to use them.

The private key stays a mounted file. It is never written to Terraform state, job logs or the database.

## 4. Security group input

The create form seeds inbound `22/tcp` and `80/tcp` from `0.0.0.0/0`. Port 22 is how the app reaches the instances; remove it and jobs fail at the "wait for SSH" step, with the reason recorded per instance.

That means instances are reachable from anywhere on 22, protected only by the key pair. This is an accepted lab trade-off. You can narrow the CIDR if you know your egress address — but it changes, and a stale rule shows up as an unreachable host rather than an obvious permission error.

## 5. Values for `.env`

| `.env` key | Where it comes from |
| --- | --- |
| `AWS_REGION` | Region of the VPC and key pair |
| `VPC_ID` | Existing VPC |
| `SUBNET_ID` | A public subnet in that VPC (no NAT gateway) |
| `STATE_BUCKET` | Bucket from step 1 |
| `KEY_PAIR_NAME` | Key pair from step 3 |
| `SSH_PRIVATE_KEY` | Path *inside the container*, e.g. `/root/.ssh/<key-pair>.pem` |
| `SSH_USER` | `ubuntu` for Ubuntu AMIs |
| `AWS_DIR` | Host path to your `.aws` directory, e.g. `C:/Users/you/.aws` |
| `SSH_DIR` | Host path to your `.ssh` directory, e.g. `C:/Users/you/.ssh` |

The remaining keys — `DATABASE_URL`, `WEB_ORIGIN`, `VITE_API_URL` — are internal defaults for the Compose network. Leave them as they are.

## 6. Costs to confirm on your account

- Parameter Store and Systems Manager: no longer used by this app.
- Instances, EBS and public IPv4: billed. Check the console after your first group.

If any of these differ on your account type, note it here before running the verification matrix.

## 7. First run

```
docker compose up --build
```

Then create a 1-instance group with nginx and both seeded rules. What you should see:

- a job with the steps `terraform init`, `terraform plan`, `terraform apply`, `wait for SSH`, `ansible`;
- the plan text in the job log;
- either per-instance `succeeded`, or a failed instance whose output is Ansible's own explanation.

If `wait for SSH` fails, check the instance's security group has 22, that `KEY_PAIR_NAME` matches, and that `SSH_DIR` really contains the private key. If Ansible exits non-zero, read the output — Ansible treats exit 2 as a failure, so do not read it as "changed".
