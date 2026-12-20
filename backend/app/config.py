"""Settings read from environment variables, with safe defaults."""
import os

# Claude models reached from Mumbai through a global inference profile.
# Confirm the exact IDs in the Bedrock console (see README, "Day-zero checks").
MODEL_ID = os.environ.get("MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0")
ESCALATION_MODEL_ID = os.environ.get("ESCALATION_MODEL_ID", "global.anthropic.claude-sonnet-4-6")

BEDROCK_REGION = os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION", "ap-southeast-2")
# Polly's Hindi voices may not be offered in every region. Point this at another
# region if Mumbai does not have the voice (README, check 4).
POLLY_REGION = os.environ.get("POLLY_REGION") or BEDROCK_REGION
POLLY_VOICE = os.environ.get("POLLY_VOICE", "Kajal")
POLLY_ENGINE = os.environ.get("POLLY_ENGINE", "neural")

# Google Safe Browsing key; empty means the check is skipped (never treated as "safe").
SAFE_BROWSING_KEY = os.environ.get("SAFE_BROWSING_KEY", "")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_MODEL_ID = os.environ.get("GROQ_MODEL_ID", "openai/gpt-oss-120b")

MAX_INPUT_CHARS = 4000
MIN_INPUT_CHARS = 3
ENABLE_LINK_EXPANSION = os.environ.get("ENABLE_LINK_EXPANSION", "true").lower() == "true"
LINK_TIMEOUT_SECONDS = 3
LINK_MAX_HOPS = 3

MAX_IMAGE_BYTES = 4_500_000  # Function URL request limit is 6 MB including base64 overhead

# Family alerts (SES sandbox: both sender and receiver must be verified addresses).
ALERT_FROM = os.environ.get("ALERT_FROM", "")
PAIRS_TABLE = os.environ.get("PAIRS_TABLE", "")
SES_REGION = os.environ.get("SES_REGION") or BEDROCK_REGION

# Google Fact Check Tools API key. Empty = the lookup says it is unavailable.
FACTCHECK_KEY = os.environ.get("FACTCHECK_KEY", "")
DAU_TIPLINE = "+91 9999025044"  # Deepfakes Analysis Unit WhatsApp tipline. Verify before the demo.

NOTES_TABLE = os.environ.get("NOTES_TABLE", "")

UPLOADS_BUCKET = os.environ.get("UPLOADS_BUCKET", "")
MAX_AUDIO_BYTES = 1_500_000  # roughly a minute of voice-note audio
