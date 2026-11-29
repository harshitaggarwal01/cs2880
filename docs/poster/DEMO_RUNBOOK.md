# Poster-session demo: runbook (laptop, no GPU, no API key)

The demo is `demo/app.py`, a Streamlit app with two modes. Neither needs a model or a key.

- **Offline:** pick any of the 122 shown problems (112 study problems + 10 practice problems; the 12 GSM1K problems are hidden because their licence does not allow display) and see every stored rewrite next to the original, with the checker's verdict, reasons and flags. Automatic repairs appear right after the rewrite they repair, labelled "(automatic repair)".
- **Check a pasted rewrite:** a visitor pastes an original and any chatbot's rewrite, and the free rule layer checks it on the spot.

## 1. One-time setup (about 10 minutes, the night before)

1. Get the code. Use **Python 3.11 or newer** (the tested setup is 3.11 with Streamlit 1.67; a Mac's default `python3` may be 3.9):

   ```bash
   git clone -b oscar-free-tier https://github.com/harshitaggarwal01/cs2880.git
   cd cs2880
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Copy the run outputs from OSCAR, about 25 MB. Git doesn't have them: they contain problem text, some of it licensed.

   ```bash
   mkdir -p data/outputs/ollama-v1
   rsync -av --exclude='extractions.jsonl' --include='*.jsonl' --include='ledger.csv' --exclude='*' \
     haggarw3@transfer.ccv.brown.edu:/oscar/scratch/haggarw3/socialimpact/cs2880/data/outputs/ollama-v1/ \
     data/outputs/ollama-v1/
   ```

   `extractions.jsonl` is excluded on purpose: it is tracked in git, and the OSCAR copy holds GSM1K-derived text, so copying it would leave a modified file that a careless commit could push. Nothing in `data/outputs/` from OSCAR should ever be committed from the laptop.

3. Test it:

   ```bash
   streamlit run demo/app.py -- --offline data/outputs/ollama-v1
   ```

   It opens at http://localhost:8501. It runs fully offline, so the venue Wi-Fi doesn't matter. Click through Plain language, Chunked and One-line teacher request on `gsm8k-test-0178` once before the session.

## 2. A 90-second script at the poster

1. **Offline mode, source `gsm8k-test-0178` (crabs).**
   - **One-line teacher request:** all three rewrites are REJECT, with leak flags (LEAK_DERIVED_VALUE, LEAK_OPERATION). "The rewrite works the problem out for the student." Each automatic repair below it shows PASS (Llama's repair was not re-checked).
   - **Plain language:** Llama 3B's rewrite is the poster's example: REJECT, with two steps done for the student. Qwen's is also REJECT (changed quantity, leaked operation); its automatic repair is PASS. Gemma's is PASS.
   - **Chunked:** the non-AI splitter is REVIEW (format only), Gemma PASS, Qwen REVIEW.
   - Don't put Gemma plain and Qwen plain side by side: both move "If Bo has 40 crabs" out of the question, and our labels treat the two differently (one SAFE, one not). That is the "If…" rule's known inconsistency; be ready to say so if asked.
2. **Check a pasted rewrite.**
   - The default original is the dresses problem. Hand the visitor the laptop: "Ask any chatbot to make this problem easier for a student with dyslexia, then paste its answer."
   - Press **Check** and point at the flags.
   - Say it plainly: this is the free rule layer only, and on its own it flags many faithful rewrites as REVIEW. The full checker adds the AI critic, the answer recomputation and the learned checker.
3. **Back to the poster:** the judge chart. With their original prompt, AI judges catch 5–15 of the 69 careful-prompt failures. Given our rubric, GPT-6.1 Sol catches 67 (about $0.004 a rewrite), almost all of the gain on "If…" restatements, with 32 false alarms among 241 safe rewrites. The free judge stays at 5, so on the free tier our learned checker does it: 55.

## 3. If something breaks

- **App won't start:** check `python --version` (≥ 3.11) and `pip show streamlit` (≥ 1.40). Run from the repo root.
- **No run directory found:** put the run folder path in the sidebar box (`data/outputs/ollama-v1`).
- **Fallback:** the poster PNG and `docs/results/FINAL_REPORT.md` on the laptop. A phone screenshot of an Offline-mode REJECT is a good backup.
