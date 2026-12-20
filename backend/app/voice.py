"""Voice notes: Amazon Transcribe (batch) turns audio into text, then the normal text check runs on it.

Flow: /voice/start stores the audio in S3 and starts a Transcribe job; the page then polls /voice/result.
Privacy: the audio object and the Transcribe job are deleted as soon as the transcript is read
(the bucket also expires objects after 1 day). The transcript is not stored by us.
Hindi and English are auto-detected between hi-IN and en-IN.
UNVERIFIED here: Transcribe accuracy on real Hindi/Hinglish voice notes and compressed WhatsApp audio."""
import json
import re
import urllib.request
import uuid

from . import config

FORMATS = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/m4a": "mp4", "audio/x-m4a": "mp4",
           "audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/amr": "amr",
           "audio/flac": "flac"}
_JOB = re.compile(r"ayn-[0-9a-f]{32}")

_s3 = None
_tr = None


def _clients():
    global _s3, _tr
    if _s3 is None:
        import boto3
        _s3 = boto3.client("s3", region_name=config.BEDROCK_REGION)
        _tr = boto3.client("transcribe", region_name=config.BEDROCK_REGION)
    return _s3, _tr


def media_format(media_type: str):
    return FORMATS.get(str(media_type).split(";")[0].strip().lower())


def start(audio: bytes, media_type: str, clients=None):
    """Return a job name, or None if the audio is not acceptable."""
    fmt = media_format(media_type)
    if not fmt or not audio or len(audio) > config.MAX_AUDIO_BYTES or not config.UPLOADS_BUCKET:
        return None
    s3, tr = clients or _clients()
    job = "ayn-" + uuid.uuid4().hex
    key = f"voice/{job}.{fmt}"
    s3.put_object(Bucket=config.UPLOADS_BUCKET, Key=key, Body=audio)
    tr.start_transcription_job(
        TranscriptionJobName=job, Media={"MediaFileUri": f"s3://{config.UPLOADS_BUCKET}/{key}"}, MediaFormat=fmt,
        IdentifyLanguage=True, LanguageOptions=["hi-IN", "en-IN"],
    )
    return job


def _fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode())


def result(job: str, clients=None, fetch=_fetch_json):
    """Return {'status': 'processing'|'failed'|'done', 'transcript': str, 'language': str}."""
    if not isinstance(job, str) or not _JOB.fullmatch(job):
        return {"status": "failed"}
    s3, tr = clients or _clients()
    try:
        j = tr.get_transcription_job(TranscriptionJobName=job)["TranscriptionJob"]
    except Exception:
        return {"status": "failed"}
    state = j.get("TranscriptionJobStatus")
    if state in ("QUEUED", "IN_PROGRESS"):
        return {"status": "processing"}
    out = {"status": "failed"}
    if state == "COMPLETED":
        try:
            data = fetch(j["Transcript"]["TranscriptFileUri"])
            text = data["results"]["transcripts"][0]["transcript"]
            out = {"status": "done", "transcript": text, "language": j.get("LanguageCode", "")}
        except Exception:
            out = {"status": "failed"}
    _cleanup(job, j, s3, tr)
    return out


def _cleanup(job, j, s3, tr):
    try:
        uri = j["Media"]["MediaFileUri"]
        s3.delete_object(Bucket=config.UPLOADS_BUCKET, Key=uri.split("/", 3)[3])
    except Exception:
        pass
    try:
        tr.delete_transcription_job(TranscriptionJobName=job)
    except Exception:
        pass
