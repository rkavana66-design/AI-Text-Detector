# AI Detector for College Admissions Essays — Prototype

A working prototype that reviews an essay and highlights **where** it shows
writing patterns associated with LLM output, and **why** — instead of
handing back a single "87% AI" score.

---

## 1. Tech stack

| Layer     | Choice                              | Why |
|-----------|--------------------------------------|-----|
| Backend   | Python 3.10+, FastAPI, Pydantic v2   | Typed request/response contracts, automatic docs at `/docs`, minimal boilerplate, no heavy ML runtime needed for a heuristic engine. |
| Frontend  | Vanilla HTML/CSS/JS (single file)    | No build step, runs by opening a file or a static server. Swappable for React later without touching the API. |
| Analysis  | Rule-based heuristics (stdlib only)  | Transparent, inspectable, fast, and — critically — doesn't pretend to be a trained classifier it isn't. See §3. |

No database is required for the prototype; each request is stateless.

---

## 2. Architecture

```
ai-essay-detector/
├── index.html                   # frontend: paste box, highlighted essay, annotation ledger
├── vercel.json                  # routes /api/* to the serverless function
├── requirements.txt             # deps for the Vercel Python build
│
├── api/                         # Vercel deployment target (serverless function)
│   ├── index.py                 # FastAPI app — same routes as backend/main.py
│   ├── schemas.py
│   └── analysis/
│       ├── segmenter.py         # text -> paragraphs -> sentences (with char offsets)
│       ├── heuristics.py        # individual, named, explainable signal functions
│       ├── scorer.py            # combines signals into flags + honest summary
│       └── lexicon.py           # phrase lists the heuristics search for
│
└── backend/                     # identical app, laid out for local dev with `uvicorn`
    ├── main.py
    ├── schemas.py
    ├── requirements.txt
    └── analysis/                # same four files as api/analysis/
```

`api/` and `backend/` contain the same application logic in two layouts:
`api/` is what Vercel deploys (it requires functions to live under `/api`),
`backend/` is a convenient copy for running locally with `uvicorn` without
touching Vercel's routing. If you change the analysis logic, apply the
change in both places (or symlink them in your own fork).

### Pipeline

1. **Segmentation** (`segmenter.py`) splits the raw essay into paragraphs, then
   sentences, while tracking each sentence's **character offset** in the
   original text. Offsets are what let the frontend highlight the exact
   substring the flag refers to, rather than a vague "somewhere in
   paragraph 3."

2. **Heuristics** (`heuristics.py`) each compute one independent, named
   signal and return plain data — no scores, no verdicts:
   - **Burstiness** — coefficient of variation of sentence length per
     paragraph. Human writing mixes short and long sentences; uniform
     length is a signal worth a look.
   - **Robotic transitions** — sentence-initial phrases ("Moreover",
     "Furthermore", "In conclusion") that are disproportionately common
     in LLM output.
   - **Cliché phrases** — a curated list of stock LLM phrasing ("plays a
     pivotal role," "delve into," "testament to").
   - **Repeated sentence openers** — multiple sentences in a paragraph
     starting with the same word, a symptom of templated structure.
   - **Lexical diversity** — type-token ratio; unusually low diversity
     over a long-enough paragraph suggests narrow, formulaic vocabulary.
   - **Punctuation uniformity** — near-identical internal sentence
     structure across a paragraph.

3. **Scoring** (`scorer.py`) attaches each triggered heuristic to the
   sentence or paragraph it applies to, writes a plain-language reason for
   each, and derives a **severity band** (`none` / `low` / `medium` /
   `high`) from how many *independent* categories fired — never a single
   composite number.

4. **API** (`main.py`) exposes `POST /api/analyze`, validates input
   length via Pydantic, catches segmentation and unexpected errors, and
   never leaks internals in a 500 response.

5. **Frontend** (`index.html`) paints the essay with sentences
   underlined/tinted by severity, and a right-hand "margin ledger" of
   annotation cards — one per flagged sentence or paragraph — each
   showing the quoted text and the specific reason(s) it was flagged.
   Clicking a highlighted sentence scrolls to its ledger card and back.

---

## 3. "Honesty in accuracy" — why there's no percentage

Single-number AI-detection scores are the core problem this brief asks us
to move past, and for good reason: published evaluations of commercial AI
detectors show meaningful false-positive rates, particularly against
non-native English writing, and none of them can back a number like "92%"
with anything a student or admissions officer can actually inspect.

This prototype takes a different approach:

- **No composite score is ever computed.** There is nothing in this
  codebase that multiplies weights into a single percentage. This is
  deliberate, not a missing feature — the summary intentionally reports
  a *distribution* (`none/low/medium/high` counts) plus the top
  triggered categories.
- **Every flag carries its evidence.** A sentence is never just "flagged"
  — the response always includes which named heuristic(s) fired and a
  plain-language reason, so the reader can evaluate the evidence rather
  than trust a black box.
- **Severity reflects independent corroboration, not model confidence.**
  A sentence needs multiple *different* heuristic categories to fire
  before it reaches "high" — one cliché phrase alone stays "low."
- **The disclaimer is not a footnote — it's part of the payload.**
  `summary.disclaimer` is returned by the API itself (see
  `scorer.build_summary`) and rendered directly in the report, stating
  plainly that these are stylistic correlations, not proof of authorship,
  and that human writers can trigger any of them while AI writers can
  avoid all of them.
- **Thresholds are named, not hidden.** Every cutoff (e.g., burstiness
  coefficient of variation < 0.28) lives in `heuristics.py` as a
  commented constant, not buried in a trained model's weights, so it can
  be reviewed, argued with, and tuned by a human.

The honest framing of this prototype is: it's a **fast, explainable first
pass that tells a human reviewer where to look**, not an authorship
verdict. A production version would want to be validated against labeled
human/AI essay pairs before any threshold is trusted, and would ideally
show its false-positive rate on human-written essays right alongside the
report.

---

## 4. Running it locally

### Backend

```bash
cd backend
python3 -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

- API docs: `http://127.0.0.1:8000/docs`
- Health check: `GET http://127.0.0.1:8000/api/health`

### Frontend

The frontend is a static file with no build step. `index.html` lives at
the project root.

```bash
python3 -m http.server 5500
```

Then open `http://127.0.0.1:5500`. The page auto-detects this setup (a
static server on a port other than 8000) and points requests at
`http://127.0.0.1:8000`, where the backend above is running. See the
`API_BASE` logic near the top of the `<script>` block in `index.html` if
you need to change this.

CORS is wide open (`allow_origins=["*"]`) for local prototyping only —
lock this down to a specific origin before deploying anywhere public.

---

## 5. Deploying to Vercel

This repo is laid out so `vercel deploy` works with no extra
configuration: `index.html` at the root is served as a static file, and
`api/index.py` is auto-detected as a Python serverless function (Vercel
treats any file under `/api` that exports an `app`/`handler` ASGI object
this way). `vercel.json` rewrites `/api/*` requests to that function so
FastAPI's own routing (`/api/analyze`, `/api/health`) takes over from
there.

### Option A — Vercel CLI

```bash
npm install -g vercel     # one-time, if you don't have it
cd ai-essay-detector
vercel login
vercel                    # deploys a preview
vercel --prod              # promotes to your production URL
```

The CLI will ask a few setup questions the first time (link to a new or
existing project, etc.) — accepting the defaults is fine for this repo.

### Option B — Vercel dashboard (via GitHub)

1. Push this repo to GitHub (see §6 below).
2. Go to [vercel.com/new](https://vercel.com/new) and import the GitHub
   repo.
3. Leave the framework preset as "Other" — no build command is needed;
   Vercel will detect `requirements.txt` and `api/index.py` automatically.
4. Click **Deploy**.

Every subsequent push to your default branch will auto-deploy. Because
the frontend calls the API via a relative `/api/analyze` path, no
environment variable or URL configuration is required — it works the
same on the preview URL, the production URL, and any custom domain you
attach later.

---

## 6. Pushing to GitHub

From inside the project folder:

```bash
git init
git add .
git commit -m "Initial commit: AI essay detector prototype"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo-name>.git
git push -u origin main
```

If `<your-repo-name>` doesn't exist yet on GitHub, create it first
(empty, no README/license/gitignore so it doesn't conflict with this
repo's own files) at [github.com/new](https://github.com/new), then run
the commands above. If you have the GitHub CLI installed, you can
combine those two steps:

```bash
gh repo create <your-repo-name> --public --source=. --remote=origin --push
```

---

## 7. Error handling summary

| Failure                                   | Behavior |
|--------------------------------------------|----------|
| Text under 50 chars / over 20,000 chars    | `400` via Pydantic validator, with a specific message |
| Text with no extractable sentences         | `400 segmentation_failed` with detail |
| Unexpected exception in analysis           | `500 internal_error`, generic client message, full traceback logged server-side only |
| Backend unreachable from frontend           | Frontend shows an inline status message rather than failing silently |

---

## 8. Where this would go next

- Swap/augment the hand-built lexicon with a small trained classifier
  (e.g., a logistic regression over stylometric features) once labeled
  data is available, while keeping the same "flag + reason" contract.
- Add per-essay export (PDF/CSV) of the ledger for advising-office
  recordkeeping.
- Track heuristic precision against a labeled human-vs-AI essay set and
  surface that calibration data in the UI disclaimer, not just in docs.
- Add auth + rate limiting before any non-local deployment.

---

*This tool does not have web search or a database of prior essays; its
signals come entirely from the text you paste in.*
