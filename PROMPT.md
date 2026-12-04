Build a working, submission-ready project for the Innodata AI Hackathon 2026, Visual Task Factory track. Do the whole job in one go: inspect the folder, reuse any working code, build the pipeline, run it, build the dashboard, and package the submission. Do not stop to ask me for manual steps unless a credential is truly missing.

Research question: When the data and question stay fixed, how does reducing the color difference between two chart series affect a vision model's accuracy?

1. Generate charts from real public data
- Use one real public dataset with comparable values across entities and years. Preferred: US Census Bureau city population estimates (Vintage 2023, cities and towns totals, e.g. sub-est2023.csv from www2.census.gov), using 2022 and 2023 population estimates. Verify the file opens and the fields exist before building on it. If it fails, pick another official open dataset with two comparable years and document why.
- Record the source URL, retrieval date, and fields used. Keep a local snapshot (public US government data is redistributable).
- Generate grouped bar chart PNGs with two series (2022 vs 2023) and a consistent legend. Each case uses a different group of 4 to 6 cities. Start with a question such as "Which city had the largest decline from 2022 to 2023?" Compute ground truth directly from the plotted values. Exclude cases with missing values, ties, or differences so small that the correct answer is ambiguous at the plotted resolution.
- Render each case at three color levels: clear, close, and very close. Change only the series colors. Keep data, question, layout, axis scale, labels, legend order, image dimensions, and background fixed. Use reproducible palettes, record the measured color distance (CIEDE2000 Delta E) for each level, and keep both series legible against the background.
- Save a manifest with case IDs, source rows, questions, expected answers, image paths, color levels, Delta E values, and the random seed.

2. Evaluate and verify
- Use one vision model. Read the API key from the system environment variables first (GEMINI_API_KEY is already set there), then the .env file in this folder as a fallback (check for GEMINI_API_KEY, OPENAI_API_KEY or ANTHROPIC_API_KEY, use the first one found, and record the exact model ID and settings). Temperature 0 where supported.
- Run each image and question in a fresh request using the same prompt and model settings. Shuffle request order with a fixed seed. Give the model only the chart image and question.
- Request a structured JSON answer. Grade it deterministically with documented normalization and explicit aliases (e.g. "New York" vs "New York city"). Save raw model outputs and grading decisions. Report API failures, refusals, and unparseable answers explicitly, and document how each affects scoring. Retry API failures up to 2 times with backoff.
- Run a 10-case pilot first. Export a review sheet (CSV plus an HTML view) with source values, expected answers, all three chart versions, raw answers, and grader decisions so I can verify the first 10 cases by hand. Mark manual checks as "pending" until I complete them. After the pilot passes, scale to 60 to 100 paired cases if runtime and budget permit.

3. Report the results
- Compare "close" and "very close" separately against "clear". For each comparison, show the number of matched cases scored and any exclusions with reasons.
- Show clear and variant accuracy on the same matched cases, the net accuracy change in percentage points, and the counts for both transitions: correct to incorrect, and incorrect to correct.
- Correct-to-incorrect rate uses baseline-correct cases as the denominator. Example: "36 of 200 baseline-correct answers became incorrect" is an 18% correct-to-incorrect rate. Net accuracy change is calculated separately using all matched scored cases and both transition counts.
- Report what the run actually shows, even if accuracy stays flat. Never fabricate or round results to look better.

4. Dashboard (must look premium)
- After the pipeline works end to end, build a results dashboard as a single polished web page. It must look premium and professional, never like a basic plain-HTML page: modern typography, clean cards, a consistent colour theme, proper spacing, responsive layout, and charts rendered properly (e.g. Chart.js or similar).
- Hero section: one actual case shown across all three color levels side by side, with the verified answer and the model's raw answer under each.
- Next to it: aggregate results (accuracy per level, net change in pp, both transition counts, correct-to-incorrect rate), the Delta E per level, and the dataset source.
- A methodology section explaining in plain words how ground truth is computed independently of any AI.

5. Repeatable build and submission pack
- One documented command that generates tasks, runs evaluation, and builds the report and dashboard. A second mode rebuilds everything from recorded responses without any new API calls.
- Automated checks: each case's variants preserve the same data and layout (only colours differ), grading handles aliases and failures as documented, and transition counts reconcile with accuracy changes. Run these checks and a smoke test, then the live 10-case pilot.
- If credentials are missing, finish and test everything else and state exactly which live step is pending.
- Keep credentials out of git (.env is already in .gitignore).
- Write a README.md covering: what it does, setup steps, the exact run commands, sample outputs, validation evidence, and a short technical explanation of the design. This is what goes in the submission.
- Add other chart types or image categories only after the core demo fully works.

6. Credits and git rules (mandatory)
- Initialise git if needed and commit as you go.
- Every git commit must carry only my name: author "Neeraj Kumar". Do NOT add "Co-Authored-By: Claude" or any other AI credit line to any commit message or PR description.
- Anywhere build credits appear (README, dashboard footer), write only "Built by Neeraj Kumar". No mention of Claude, Claude Code, ChatGPT or Codex.

Finish by telling me: the exact run command, the dashboard path, the review sheet path, and the results actually observed.
