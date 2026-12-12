"""OPTIONAL: DynamoDB versions of the two atomic operations (not used by the local demo).
Requires: pip install boto3, AWS credentials, and the tables from dynamodb_design.md.
NOT TESTED in this package (no AWS account was available when it was written).
"""
import time

import boto3
from botocore.exceptions import ClientError


class DynamoLedger:
    def __init__(self, region="ap-south-1", prefix="cloudfence_"):
        self.db = boto3.resource("dynamodb", region_name=region)
        self.tx = self.db.Table(prefix + "transactions")
        self.auth = self.db.Table(prefix + "authorizations")
        self.client = self.db.meta.client
        self.prefix = prefix

    def reserve(self, agent_id, digest, nonce, tx_ref, epoch):
        """Atomically consume the nonce AND create the ledger row, or do neither."""
        try:
            self.client.transact_write_items(TransactItems=[
                {"Update": {"TableName": self.prefix + "authorizations", "Key": {"nonce": {"S": nonce}},
                            "UpdateExpression": "SET #s = :c",
                            "ConditionExpression": "#s = :i AND digest = :d",
                            "ExpressionAttributeNames": {"#s": "status"},
                            "ExpressionAttributeValues": {":c": {"S": "CONSUMED"}, ":i": {"S": "ISSUED"},
                                                          ":d": {"S": digest}}}},
                {"Put": {"TableName": self.prefix + "transactions",
                         "Item": {"agent_id": {"S": agent_id}, "digest": {"S": digest},
                                  "status": {"S": "NEW"}, "tx_ref": {"S": tx_ref},
                                  "epoch": {"N": str(epoch)}, "created_at": {"N": str(time.time())}},
                         "ConditionExpression": "attribute_not_exists(digest)"}},
            ])
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "TransactionCanceledException":
                return False  # duplicate digest or auth already consumed
            raise

    def bump_epoch(self, agent_id):
        r = self.db.Table(self.prefix + "epochs").update_item(
            Key={"agent_id": agent_id}, UpdateExpression="ADD epoch :one",
            ExpressionAttributeValues={":one": 1}, ReturnValues="UPDATED_NEW")
        return int(r["Attributes"]["epoch"])
