# Poster-session demo: runbook (laptop, no GPU, no API key)

The demo is `demo/app.py`, a Streamlit app with two modes. Neither needs a model or a key.

- **Offline:** pick any of the 124 study problems and see every stored rewrite next to the original, with the checker's verdict, reasons and flags.
- **Check a pasted rewrite:** a visitor pastes an original and any chatbot's rewrite, and the free rule layer checks it on the spot.

## 1. One-time setup (about 10 minutes, the night before)

1. Get the code:

   ```bash
   git clone -b oscar-free-tier https://github.com/harshitaggarwal01/cs2880.git
   cd cs2880
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Copy the run outputs from OSCAR, about 25 MB. Git doesn't have them: they contain problem text, some of it licensed.

   ```bash
   mkdir -p data/outputs/ollama-v1
   rsync -av --include='*.jsonl' --include='ledger.csv' --exclude='*' \
     haggarw3@transfer.ccv.brown.edu:/oscar/scratch/haggarw3/socialimpact/cs2880/data/outputs/ollama-v1/ \
     data/outputs/ollama-v1/
   scp haggarw3@transfer.ccv.brown.edu:/oscar/scratch/haggarw3/socialimpact/cs2880/data/frozen/ext_gsm1k.jsonl data/frozen/
   ```

   The GSM1K file stays on the laptop. Do not commit it.

3. Test it:

   ```bash
   streamlit run demo/app.py -- --offline data/outputs/ollama-v1
   ```

   It opens at http://localhost:8501. It runs fully offline, so the venue Wi-Fi doesn't matter.

## 2. A 90-second script at the poster

1. **Offline mode, source `gsm8k-test-0178` (crabs).**
   - Show the one-line-request rewrites: REJECT, with LEAK_DERIVED_VALUE and LEAK_OPERATION flags. "The rewrite works the problem out for the student."
   - Then the careful-prompt rewrites. Gemma and Qwen keep the task (PASS or REVIEW). Llama 3B's plain-language rewrite is the poster's example: REJECT, with two steps done for the student.
2. **Check a pasted rewrite.**
   - Hand the visitor the laptop: "Ask any chatbot to make this problem easier for a student with dyslexia, then paste its answer."
   - Press **Check** and point at the flags.
   - Say it plainly: this is the free rule layer only. The full checker adds the AI critic, the answer recomputation and the learned checker.
3. **Back to the poster:** the careful-prompt chart. AI judges catch 5–15 of 69 failures; our learned checker catches 55.

## 3. If something breaks

- **App won't start:** check `pip show streamlit` (≥ 1.40). Run from the repo root.
- **No run directory found:** put the run folder path in the sidebar box (`data/outputs/ollama-v1`).
- **Fallback:** the poster PNG and `docs/results/FINAL_REPORT.md` on the laptop. A phone screenshot of an Offline-mode REJECT is a good backup.
