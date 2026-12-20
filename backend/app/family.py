"""Family pairing and alerts. Best effort: a failure here never changes the verdict.

Pairing: a family member creates a 6-digit code tied to their email (/pair). The parent enters the code.
When a check ends red or amber and a code is set, the family member gets an email with the verdict,
reason and action. The message text itself is NOT sent.
LIMITS: the email address is not verified by us. In the SES sandbox only verified addresses
receive mail, which is what keeps this from being abused during the hackathon."""
import secrets
import time

from . import config

_ddb = None
_ses = None


def _table():
    global _ddb
    if _ddb is None:
        import boto3
        _ddb = boto3.resource("dynamodb", region_name=config.BEDROCK_REGION).Table(config.PAIRS_TABLE)
    return _ddb


def create_pair(email: str):
    if not config.PAIRS_TABLE or "@" not in email or len(email) > 254:
        return None
    code = f"{secrets.randbelow(10**6):06d}"
    _table().put_item(Item={"code": code, "email": email.strip(), "ttl": int(time.time()) + 7 * 86400})
    return code


def lookup(code: str):
    if not config.PAIRS_TABLE or not code.isdigit() or len(code) != 6:
        return None
    item = _table().get_item(Key={"code": code}).get("Item")
    if not item or item.get("ttl", 0) < time.time():
        return None
    return item["email"]


def alert(code: str, result: dict) -> bool:
    global _ses
    try:
        if result["tier"] not in ("red", "amber") or not config.ALERT_FROM:
            return False
        to = lookup(code)
        if not to:
            return False
        if _ses is None:
            import boto3
            _ses = boto3.client("sesv2", region_name=config.SES_REGION)
        body = (f"Asli Ya Nakli checked a message your family member received.\n\n"
                f"Result: {result['label']}\nWhy: {result['reason']}\nAdvice given: {result['action']}\n\n"
                f"The message text was not sent to you. Please call them and check they are fine.")
        _ses.send_email(
            FromEmailAddress=config.ALERT_FROM,
            Destination={"ToAddresses": [to]},
            Content={"Simple": {"Subject": {"Data": f"Family alert: {result['label']}"}, "Body": {"Text": {"Data": body}}}},
        )
        return True
    except Exception:
        return False
