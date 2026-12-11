# Rules vs LLMs — How to Run This Project

This project has two parts:

- **Project A**: a tax calculator for Indian salaried people (`project_a` folder)
- **Project B**: a checker that finds bad data in NYC 311 complaint records (`project_b` folder)

Follow the steps **in order**. Copy each command **exactly**, paste it into Terminal and press **Enter**.

---

## PART 0 — One-time setup (needs internet, about 5 minutes)

You only do this once. After this, Part 1 works with no internet.

**Step 1. Open Terminal.**
Press `Cmd + Space`, type `Terminal`, press Enter.

**Step 2. Go into the project folder.**
```bash
cd ~/ProjectsMain/Praveen
```

**Step 3. Check that Python is installed.**
```bash
python3 --version
```
You should see `Python 3.10` or higher (3.11, 3.12 …).
❌ If you see "command not found" or a number below 3.10, install Python from https://www.python.org/downloads/ and repeat this step.

**Step 4. Make a private Python space for this project.**
```bash
python3 -m venv .venv
```

**Step 5. Turn it on.**
```bash
source .venv/bin/activate
```
You should now see `(.venv)` at the start of the line.
⚠️ **Every time you open a new Terminal**, repeat Step 2 and Step 5 first.

**Step 6. Install the needed packages.**
```bash
pip install -r requirements.txt
```
Wait until it finishes. Some yellow warnings are fine; red `ERROR` lines are not.

**Step 7. Create your settings file.**
```bash
cp .env.example .env
```

✅ Setup is done.

---

## PART 1 — Run it OFFLINE (no internet, no AI)

This runs everything that does not need an AI model:
- the tax calculator
- the test cases
- the rule-based text reader
- all the rule and statistics data checks

**Step 1.** Do Part 0 Steps 2 and 5 (go to the folder, turn on `.venv`).

**Step 2. Turn off the AI parts.**
Open the `.env` file in any text editor. Change the first setting line to:
```
LLM_BACKEND=none
```
Save the file.

**Step 3. Run everything.**
```bash
python run_all.py
```
It takes about 1–3 minutes. You will see sections like `=== A1 generate test suite ===`.

**Step 4. See the results.**
They are saved as files in:
- `project_a/results/` → tax calculator tables
- `project_b/results/` → data-check tables

Open the `.md` files in any text editor.

⚠️ **Project B used FAKE practice data here.** Its numbers are only for practice. Do not put them in your submission. To use the real data, see Part 2, Step 2.

**Step 5 (optional). Try the tax calculator yourself.**
```bash
python -m project_a.app
```
Type something like `I'm 28, salary 15 lakh, I invest 1.5 lakh in PPF` and press Enter.
If it asks a question, type the answer and press Enter. It then shows the tax under both regimes, line by line.

---

## PART 2 — Run it ONLINE (full version, with real data and AI)

This adds three things: the **real NYC data**, the **AI parts**, and the **official checks**.

### Step 1. Choose your AI. Pick ONE: Option A or Option B.

**Option A — Local AI with Ollama (free, works offline after one download)**
1. Download and install Ollama from https://ollama.com
2. Download the AI model (about 5 GB, one time):
   ```bash
   ollama pull qwen2.5:7b-instruct
   ```
3. Open the `.env` file and set:
   ```
   LLM_BACKEND=ollama
   ```
4. Keep the Ollama app running in the background while you work.

**Option B — Google Gemini (free tier, needs internet)**
1. Go to https://aistudio.google.com, sign in, and click **Get API key**. Copy the key.
2. Open the `.env` file and set:
   ```
   LLM_BACKEND=gemini
   GEMINI_API_KEY=paste-your-key-here
   ```
3. If you later see errors containing `429`, you are going too fast. Lower `GEMINI_RPM=8` to `GEMINI_RPM=4`.

### Step 2. Download the real NYC 311 data (about 300,000 rows, roughly 10–20 minutes)
```bash
python -m project_b.download --random-days 60 --per-day 5000
```
When it finishes, you have the file `project_b/data/nyc311_2023.csv`. From now on, the project uses this real data automatically.

### Step 3. Let the AI write the tax rules (needed for "implementation C")
Run these three lines one by one:
```bash
python -m project_a.compiler compile --fy 2024-25
python -m project_a.compiler review  --fy 2024-25
python -m project_a.compiler approve --fy 2024-25
```
- `review` prints the differences between the AI's rules and the hand-written rules.
- **Before you approve, write down every difference.** You need them for `AI_USAGE.md` and `RESULTS_A.md`.

Then do the same for the new tax year:
```bash
python -m project_a.compiler compile --fy 2025-26
python -m project_a.compiler review  --fy 2025-26
python -m project_a.compiler approve --fy 2025-26
```

### Step 4. Run everything with AI
```bash
python run_all.py --llm
```
This can take **30–90 minutes** (the AI is slow). Leave the Terminal open.
If you run it again, it is fast, because AI answers are saved in the `.llm_cache` folder.

### Step 5. Check 30 cases against the government calculator (by hand, about 1–2 hours)
1. Open `project_a/tests/official_checks.csv` in Excel or Numbers.
2. For each row, enter the numbers into the official Income Tax Department tax calculator (incometaxindia.gov.in).
3. Type the calculator's answers into the `official_old` and `official_new` columns. Save the file as **CSV**.
4. Run:
   ```bash
   python -m project_a.tests.check_official
   ```
   You want to see `30/30 checked ... 0 mismatches`.
   If there are mismatches, those cases need fixing before you submit.

### Step 6. Check the tax numbers are correct
Open `project_a/rules/fy2024_25.json` and `fy2025_26.json`. Compare the slabs, limits and rates with the official Income Tax website.
These were typed in, not copied from the official site, so **you must check them**.

---

## PART 3 — Before you submit

1. **Copy the tables** from `project_a/results/` and `project_b/results/` into:
   - `RESULTS_A.md`
   - `RESULTS_B.md`
   - `DECISION_MATRIX.md`

   Replace every `TODO`.
2. **Fill in `AI_USAGE.md`.** Include one real place where the AI was wrong (the `review` step in Part 2 Step 3 is the easiest source).
3. **Write the times for the law change** in `RESULTS_A.md`: how many minutes it took to update each of the three versions.
4. **Put it on GitHub as a PRIVATE repo:**
   ```bash
   git init
   git add .
   git commit -m "Rules vs LLMs take-home"
   ```
   Then on github.com:
   1. Click **New repository**, name it, and choose **Private**. Do **not** add a README.
   2. Run the two commands GitHub shows you (`git remote add …` and `git push …`).
   3. Go to **Settings → Collaborators** and add the hiring team.

   Your `.env` file (with your API key) is **never** uploaded; `.gitignore` blocks it.
5. **Read every file.** In the interview they will ask you to change the code live.

---

## If something goes wrong

| You see | Do this |
|---|---|
| `No module named ...` | You forgot to turn on `.venv`. Run `source .venv/bin/activate` (and be in the project folder) |
| `command not found: python` | Use `python3` instead of `python` |
| `skip B: no LLM backend reachable` | The AI is off. Check `LLM_BACKEND` in `.env`, and if using Ollama, make sure the app is open |
| `skip C: ... has not been reviewed` | Do Part 2 Step 3 (compile → review → approve) |
| `skip C: No such file` | Same as above. The AI rules have not been made yet |
| `429` / `RESOURCE_EXHAUSTED` | Gemini free limit hit. Wait a few minutes, or lower `GEMINI_RPM` in `.env` |
| Download stops with an error | Run the download command again |
| `synthetic stand-in data` warning | You have not downloaded the real data. Do Part 2 Step 2 |

---

## What is finished and what is not

**✅ Finished (code is written):**
- Tax calculator in 3 versions: hand-written rules, AI at question time, AI-written rules
- 418 test cases, 50 plain-language descriptions, and the text reader that asks questions instead of guessing
- The FY 2025-26 law change in the hand-written rules
- Data checker: fake practice data, real-data downloader, 12 kinds of data errors, 3 types of checkers, combined pipeline, cost projection
- One command to run everything: `run_all.py`

**❌ Not done yet (you must do it):**
- Real measurements (Parts 1 and 2)
- Running the AI parts (Part 2)
- The 30 official calculator checks (Part 2 Step 5)
- Checking the tax numbers against official sources (Part 2 Step 6)
- Filling in the TODOs in the 4 result files (Part 3)
- The GitHub upload (Part 3)
- Unit tests (left out on purpose)

---

## Where things are

| Folder / file | What it is |
|---|---|
| `run_all.py` | Runs everything |
| `.env` | Your settings (which AI to use, API key) |
| `project_a/` | Tax calculator |
| `project_a/rules/` | Hand-written tax rules (one file per year) |
| `project_a/rule_text/` | Tax rules in plain text (the AI reads these) |
| `project_a/compiled/` | Tax rules written by the AI (empty until Part 2 Step 3) |
| `project_a/tests/` | Test cases, descriptions, official-check sheet |
| `project_b/` | Data checker |
| `project_b/data/` | The NYC data (downloaded or fake) |
| `project_b/pipeline_config.json` | Which checker is used for which problem |
| `*/results/` | All output tables appear here after running |
| `RESULTS_A.md`, `RESULTS_B.md`, `DECISION_MATRIX.md`, `AI_USAGE.md` | Submission documents to fill in |
