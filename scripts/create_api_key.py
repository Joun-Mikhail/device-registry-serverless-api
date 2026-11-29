"""Create the API key parameter that the authorizer checks against.

CloudFormation cannot create SSM SecureString parameters, so this runs once
before the first ``sam deploy``. It generates a random key, stores it as a
SecureString (standard tier, encrypted with the AWS managed ``aws/ssm`` key) and
never prints it.

    python scripts/create_api_key.py                 # create if missing
    python scripts/create_api_key.py --rotate        # replace the existing key

Running it again without ``--rotate`` is a no-op, so it is safe in CI.
"""

from __future__ import annotations

import argparse
import secrets
import sys

import boto3
from botocore.exceptions import ClientError

DEFAULT_NAME = "/device-registry/dev/api-key"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", default=DEFAULT_NAME, help="SSM parameter name")
    parser.add_argument("--region", default=None, help="AWS region (default: from the AWS config)")
    parser.add_argument("--rotate", action="store_true", help="overwrite an existing key")
    args = parser.parse_args()

    client = boto3.client("ssm", region_name=args.region)
    try:
        client.put_parameter(
            Name=args.name,
            Description="Shared API key accepted by the Device Registry HTTP API.",
            Value=secrets.token_urlsafe(32),
            Type="SecureString",
            Tier="Standard",
            Overwrite=args.rotate,
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ParameterAlreadyExists":
            print(f"{args.name} already exists; leaving it unchanged (use --rotate to replace it).")
            return 0
        raise

    print(f"{'Rotated' if args.rotate else 'Created'} {args.name} (value not shown).")
    if args.rotate:
        print("The authorizer caches the key for up to 5 minutes, so the old key keeps working until then.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
