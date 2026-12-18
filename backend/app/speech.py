"""Spoken verdict through Amazon Polly. Any failure means no audio, never a broken check."""
import base64

from . import config

_client = None


def synthesize(text: str, language: str):
    """Return base64 mp3 or None."""
    global _client
    try:
        if _client is None:
            import boto3
            _client = boto3.client("polly", region_name=config.POLLY_REGION)
        resp = _client.synthesize_speech(
            Text=text, OutputFormat="mp3", VoiceId=config.POLLY_VOICE, Engine=config.POLLY_ENGINE,
            LanguageCode="hi-IN" if language == "hi" else "en-IN",
        )
        return base64.b64encode(resp["AudioStream"].read()).decode()
    except Exception:
        return None
