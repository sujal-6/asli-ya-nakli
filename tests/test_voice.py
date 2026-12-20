import os, sys, unittest, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app import voice, config, handler

class FakeS3:
    def __init__(self): self.objs = {}
    def put_object(self, Bucket, Key, Body): self.objs[Key] = Body
    def delete_object(self, Bucket, Key): self.objs.pop(Key, None)

class FakeTr:
    def __init__(self, state="COMPLETED"): self.jobs = {}; self.state = state; self.deleted = []
    def start_transcription_job(self, **k): self.jobs[k["TranscriptionJobName"]] = k
    def get_transcription_job(self, TranscriptionJobName):
        k = self.jobs[TranscriptionJobName]
        return {"TranscriptionJob": {"TranscriptionJobStatus": self.state, "Media": k["Media"], "LanguageCode": "hi-IN",
                                      "Transcript": {"TranscriptFileUri": "https://x/t.json"}}}
    def delete_transcription_job(self, TranscriptionJobName): self.deleted.append(TranscriptionJobName)

class V(unittest.TestCase):
    def setUp(self): config.UPLOADS_BUCKET = "b"
    def test_start_and_result_cleans_up(self):
        s3, tr = FakeS3(), FakeTr()
        job = voice.start(b"abc", "audio/webm;codecs=opus", (s3, tr))
        self.assertTrue(job.startswith("ayn-")); self.assertEqual(len(s3.objs), 1)
        self.assertEqual(tr.jobs[job]["LanguageOptions"], ["hi-IN", "en-IN"])
        r = voice.result(job, (s3, tr), fetch=lambda u: {"results": {"transcripts": [{"transcript": "otp batao"}]}})
        self.assertEqual((r["status"], r["transcript"]), ("done", "otp batao"))
        self.assertEqual(s3.objs, {}); self.assertEqual(tr.deleted, [job])
    def test_processing(self):
        s3, tr = FakeS3(), FakeTr("IN_PROGRESS"); job = voice.start(b"abc", "audio/mp4", (s3, tr))
        self.assertEqual(voice.result(job, (s3, tr))["status"], "processing"); self.assertEqual(len(s3.objs), 1)
    def test_bad_inputs(self):
        s3, tr = FakeS3(), FakeTr()
        self.assertIsNone(voice.start(b"abc", "video/mp4", (s3, tr)))
        self.assertIsNone(voice.start(b"", "audio/webm", (s3, tr)))
        self.assertIsNone(voice.start(b"x" * (config.MAX_AUDIO_BYTES + 1), "audio/webm", (s3, tr)))
        self.assertEqual(voice.result("../../etc/passwd", (s3, tr))["status"], "failed")
    def test_failed_job_cleans_up(self):
        s3, tr = FakeS3(), FakeTr("FAILED"); job = voice.start(b"abc", "audio/webm", (s3, tr))
        self.assertEqual(voice.result(job, (s3, tr))["status"], "failed"); self.assertEqual(s3.objs, {})
    def test_handler_bad(self):
        ev = {"requestContext": {"http": {"method": "POST", "path": "/voice/start"}}, "body": json.dumps({"audio_b64": "!!"})}
        self.assertEqual(handler.lambda_handler(ev)["statusCode"], 400)

if __name__ == "__main__": unittest.main()
