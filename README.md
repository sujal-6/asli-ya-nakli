# Asli Ya Nakli (scam check for parents)

A parent pastes a suspicious message. They get a verdict (Likely scam / Looks risky, verify first / Cannot tell / No red flags found), one safe action, and a spoken version in Hindi or English. It never says "safe" or "genuine".

**Status: all six modes built.** Voice notes: record or pick audio, Amazon Transcribe (auto hi-IN / en-IN), then the normal text check on the transcript; audio and the Transcribe job are deleted once read. Unverified: real Hindi/Hinglish accuracy and whether Transcribe reads the S3 object with the function's own permissions (if the job fails, check CloudWatch and the bucket permissions).

**Day 3.** Community notes are built (family notes show at once; others after 3 ratings from 2+ families at 70% helpful; source link required; demo seed notes carry a badge; run `scripts/seed_notes.py` after deploy). Known limit: a 'family' is a pairing code anyone can create, so it is easy to game. Not built yet: voice notes.

**Earlier:** Also built: "Is this forward true?" (Google Fact Check Tools API, needs `FactCheckKey`; shows the fact-checkers' own rating and asks if it is the same claim) and the AI-picture check (a hint of possible signs, never a verdict; hands off to the Deepfakes Analysis Unit tipline, number to be verified). Community notes and voice notes are not built yet.

**Day 2.** Text and screenshot checks, complaint draft, and family alerts (SES + DynamoDB pairing) are built. Voice notes, fact-check, AI-image check and community notes are next.

Family alerts: set the `AlertFrom` parameter to an SES-verified sender, and verify each family email in SES (sandbox). The alert email carries the verdict, reason and advice, never the message text. Screenshots are read by Bedrock vision; a quote check runs against the model's own reading, so a screenshot result is labelled as AI-read.

## How it decides
1. Code extracts links, phones, UPI IDs; checks links (allow-list, lookalike, shortener, .apk, optional Google Safe Browsing).
2. One Bedrock call (Claude Haiku 4.5; Sonnet 4.6 if the answer is invalid) returns tactics with exact quotes.
3. Code drops any quote not found verbatim in the message, then assigns the tier. Red needs a hard signal. The model cannot set red alone.
4. Actions are hand-written. The model writes only a short reason, which is checked for banned words ("safe", "fake", ...).
5. Amazon Polly reads it aloud. The message text is never stored or logged.

## Run tests (no AWS needed)
    python3 -m pytest tests -q
    python3 dev/mock_server.py     # DEV ONLY fake model, http://127.0.0.1:8765

## Deploy
    sam build && sam deploy --guided --region ap-south-1
Copy `ApiUrl` into `frontend/config.js`, then host `frontend/` (S3 static site or Amplify). It is plain HTML/JS, no build step.

## Day-zero checks (not verified here)
- Bedrock model access for both model IDs in `backend/app/config.py` (global inference profiles from ap-south-1).
- Polly Hindi voice "Kajal" in Mumbai; else set `PollyRegion`.
- New Function URLs sometimes return 403 until both `lambda:InvokeFunctionUrl` and `lambda:InvokeFunction` permissions exist.
- Tighten CORS in `template.yaml` to your site URL.

## Needs a human
- `backend/data/allowlist.json` is a DRAFT. Verify every domain.
- `backend/app/actions.py` helplines and Hindi wording: check against official sources and listen once.
- Evaluation: `python3 eval/run_eval.py eval/testset.sample.jsonl --api <ApiUrl>`. The sample has 12 invented items only; write the real 120-item set yourself (60/60, 60 held out, frozen before tuning). Report the red false-positive rate first.

## Hackathon rules
- Run `git init` and commit yourself during the event dates; history should show work done in the event.
- Never commit keys. Use no real people's messages or data in samples or the video.
- List AI tools in the writeup: this code was written with Claude (Anthropic) as a coding assistant.
