# Asli Ya Nakli: a scam shield for parents

A parent pastes a message, sends a screenshot, records a voice note, or asks "Is this forward true?". They get one of four verdicts (**Likely scam**, **Looks risky, verify first**, **Cannot tell**, **No red flags found**), one safe action in plain Hindi or English, and a spoken version. It never says "safe" or "genuine".

Built for the WeMakeDevs x AWS Winter Hacks. Written with Claude (Anthropic) as a coding assistant; see `docs/WRITEUP.md` for the disclosure.

## Features
| Mode | What it does |
|---|---|
| Text | Verdict, reason, action, highlighted quotes, link checks, spoken answer (Amazon Polly) |
| Screenshot | Bedrock vision reads the text, then the same code checks run. Labelled "read by AI" |
| Voice note | Amazon Transcribe (auto hi-IN / en-IN), then the text check. Audio and job deleted after reading |
| Is this forward true? | Google Fact Check Tools API. Shows named fact-checkers' own ratings and asks "same claim?" |
| AI picture | Hint of possible signs (needs two different signs), never a verdict. Points to the Deepfakes Analysis Unit tipline |
| Family alert | Parent enters a 6-digit code from a family member; risky results email that person (verdict only, never the message) |
| Complaint draft | Fill-in draft for 1930 and cybercrime.gov.in |
| Community notes | Family notes on forwards and pictures; others see a note after 3 ratings from 2+ families at 70% helpful |

Seasonal families added: `invitation_apk`, `festive_pass_or_charity`, `appointment_booking_number`. A named `.apk` file in a message is a hard signal in code. No fog or road-closure family, because no source documents those scams.

## How a verdict is made
1. **Code** extracts links, phones and UPI IDs, and checks links (allow-list, lookalike domains, shorteners, punycode, `.apk`, optional Google Safe Browsing). Failed or skipped lookups mean "unknown", never "safe".
2. **One model call** (Claude Haiku 4.5 on Bedrock; Sonnet 4.6 if the answer is invalid) returns tactics with exact quotes through a forced tool schema. The message is treated as untrusted data.
3. **Code verifies** every quote appears in the message, then assigns the tier. Red needs a hard signal; the model cannot set red alone. A message the model marks as a warning is demoted to amber.
4. **Wording is hand-written** (`actions.py`). The model only writes a short reason, which is checked for banned words and phone numbers.
5. **Failure is honest**: if the model is unavailable, code-found signals still work and everything else is "Cannot tell".

**Fallback model:** if the Bedrock call fails and `GroqApiKey` is set, text checks fall back to Groq (`openai/gpt-oss-120b` by default). That sends the message text to Groq, outside AWS. Leave `GroqApiKey` empty to keep everything inside AWS. Images and voice never use the fallback.

## Stack
- **Frontend:** plain HTML/CSS/ES modules in `frontend/` (no build step), hosted on AWS Amplify.
- **Backend:** one AWS Lambda (Python 3.12) behind a Function URL, `backend/app/`.
- **AWS services:** Bedrock, Lambda, Polly, Transcribe, DynamoDB (pairing codes, notes), S3 (voice uploads, 1-day expiry), SES (family alerts), Amplify, CloudFormation via AWS SAM.
- **External:** Google Fact Check Tools API, optional Google Safe Browsing, optional Groq fallback.

## Repo map
    backend/app/      handler.py (routes) pipeline.py llm.py tiering.py links.py entities.py
                      actions.py wording.py speech.py voice.py factcheck.py imagecheck.py
                      notes.py family.py complaint.py config.py
    backend/data/     allowlist.json (DRAFT official domains)
    frontend/         index.html styles.css app.js i18n.js api.js config.js family.html
    eval/             run_eval.py metrics.py testset.sample.jsonl
    dev/              mock_server.py (DEV ONLY fake model)
    scripts/          seed_notes.py
    tests/            73 unit tests, no AWS needed
    template.yaml     SAM template

## Run locally (no AWS needed)
    python3 -m pytest tests -q
    python3 dev/mock_server.py        # http://127.0.0.1:8765 serves the page and a FAKE keyword model
The page uses the same origin when opened from localhost, so it talks to the mock. To point a local page at the deployed API, open it with `?api=https://<function-url>`.
The mock model is for UI work only. Never use it for the demo or for evaluation numbers.

## Deploy
Needs the AWS CLI, SAM CLI, Python 3.12, `aws configure` done, Bedrock model access, and SES identities verified (sandbox).

    sam build
    sam deploy --guided
Parameters: `AlertFrom` (SES-verified sender), `FactCheckKey`, `SafeBrowsingKey` (optional), `GroqApiKey` (optional fallback), `PollyRegion` (if Polly has no Hindi voice in the stack region), `ModelId` / `EscalationModelId`.

Then:
1. Put the `ApiUrl` output in `frontend/config.js` (a trailing slash is fine).
2. Set `AllowOrigins` in `template.yaml` to your Amplify URL and redeploy.
3. Upload `frontend/` to Amplify (Deploy without Git).
4. Optional demo notes: `NOTES_TABLE=<table> AWS_REGION=<region> python3 scripts/seed_notes.py` (invented, badge "Demo data").

## Known limits
- Allow-list, helplines and Hindi texts are hand-written drafts; a person must verify them.
- Screenshots and voice notes are read by AI and can be misread. Transcribe accuracy on real Hindi/Hinglish voice notes is untested.
- The AI-picture check is a hint, not a detector.
- A "family" is a pairing code anyone can create, so community ratings can be gamed. The family-alert email address is not verified by us; SES sandbox limits who can receive mail.
- Link expansion resolves hostnames before connecting, so a DNS-rebinding attacker could in theory get past the public-address check. Acceptable for a demo, not for production.
- No rate limiting on the public Function URL.

## Evaluation
    python3 eval/run_eval.py eval/testset.sample.jsonl --api <ApiUrl>
`testset.sample.jsonl` is 20 invented items, a smoke test only. The real set (60 scam / 60 genuine, at least 25 hard genuine, half held out and frozen before tuning) must be written by hand. Report the false-alarm rate on genuine messages first. With 0 errors in 60, the 95% upper bound is still about 5%.

## Hackathon rules
Never commit keys or real people's messages. `.venv/`, `.aws-sam/` and `samconfig.toml` are git-ignored. Commit history should show work done during the event dates.
