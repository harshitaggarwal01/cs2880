# Solve test (ollama-v1)

Weak solvers answer each original and each labelled first-pass rewrite with one prompt (`prompts/solve_v1.txt`, sha256 `dca212d21278`); answers are scored against the ORIGINAL gold. Accuracy per text = share correct over 4 solves (greedy T=0 seed 2880 + 3 samples T=0.7 seeds 1-3). diff = acc(rewrite) - acc(original), mean over rewrites; 95% CI: source-clustered bootstrap (B=10000). Method: `docs/methods/solve_test.md`.

Solvers: `llama3.2:3b`, `gemma3:1b`. Labelled first-pass rewrites: 648; paired with a solvable original: 642 (no rewrite record 0, non-numeric gold 6, label text != solved text 0).


## Solver accuracy on the originals

| solver      |   sources |   acc_mean4 |   acc_greedy |   rewrites_with_4_solves |   no_number_rewrites |
|:------------|----------:|------------:|-------------:|-------------------------:|---------------------:|
| llama3.2:3b |       111 |       0.755 |        0.730 |                      642 |                0.001 |
| gemma3:1b   |       111 |       0.356 |        0.351 |                      642 |                0.003 |


## All LLM rewrites (plain + chunked + naive), mean of 4 solves

Primary cells: SAFE (=0), leak_only (>0, 'easier to solve'), changed_math (<0, 'the task changed').

| solver      | group          | transformation   |   n_rewrites |   n_sources |   acc_original |   acc_rewrite | diff_ci                 | verdict                  |
|:------------|:---------------|:-----------------|-------------:|------------:|---------------:|--------------:|:------------------------|:-------------------------|
| gemma3:1b   | SAFE           | llm_all          |          259 |          69 |          0.380 |         0.394 | +0.014 [-0.030, +0.058] | consistent (CI covers 0) |
| gemma3:1b   | leak_only      | llm_all          |          182 |          87 |          0.364 |         0.603 | +0.239 [+0.141, +0.337] | supported                |
| gemma3:1b   | changed_math   | llm_all          |          150 |          64 |          0.333 |         0.447 | +0.113 [+0.019, +0.205] | contradicted             |
| gemma3:1b   | changed_answer | llm_all          |          146 |          62 |          0.320 |         0.442 | +0.122 [+0.026, +0.218] | contradicted             |
| gemma3:1b   | other_unsafe   | llm_all          |           14 |          13 |          0.250 |         0.375 | +0.125 [-0.125, +0.375] |                          |
| gemma3:1b   | all            | llm_all          |          605 |         111 |          0.361 |         0.469 | +0.109 [+0.057, +0.162] |                          |
| llama3.2:3b | SAFE           | llm_all          |          259 |          69 |          0.738 |         0.742 | +0.004 [-0.036, +0.044] | consistent (CI covers 0) |
| llama3.2:3b | leak_only      | llm_all          |          182 |          87 |          0.779 |         0.863 | +0.084 [+0.029, +0.142] | supported                |
| llama3.2:3b | changed_math   | llm_all          |          150 |          64 |          0.753 |         0.758 | +0.005 [-0.063, +0.070] | inconclusive             |
| llama3.2:3b | changed_answer | llm_all          |          146 |          62 |          0.747 |         0.753 | +0.007 [-0.061, +0.075] | inconclusive             |
| llama3.2:3b | other_unsafe   | llm_all          |           14 |          13 |          0.679 |         0.696 | +0.018 [-0.232, +0.269] |                          |
| llama3.2:3b | all            | llm_all          |          605 |         111 |          0.753 |         0.781 | +0.029 [-0.008, +0.067] |                          |


## By transformation, mean of 4 solves (exploratory; other groups in the CSV)

| solver      | group        | transformation   |   n_rewrites |   n_sources |   acc_original |   acc_rewrite | diff_ci                 | verdict                  |
|:------------|:-------------|:-----------------|-------------:|------------:|---------------:|--------------:|:------------------------|:-------------------------|
| gemma3:1b   | SAFE         | chunked          |           81 |          48 |          0.395 |         0.401 | +0.006 [-0.058, +0.074] | consistent (CI covers 0) |
| gemma3:1b   | SAFE         | control          |           35 |          35 |          0.329 |         0.343 | +0.014 [-0.079, +0.114] | consistent (CI covers 0) |
| gemma3:1b   | SAFE         | naive            |           23 |          21 |          0.337 |         0.478 | +0.141 [-0.062, +0.344] | consistent (CI covers 0) |
| gemma3:1b   | SAFE         | plain            |          155 |          60 |          0.379 |         0.377 | -0.002 [-0.041, +0.034] | consistent (CI covers 0) |
| gemma3:1b   | changed_math | chunked          |           38 |          25 |          0.316 |         0.329 | +0.013 [-0.101, +0.129] | inconclusive             |
| gemma3:1b   | changed_math | naive            |           89 |          57 |          0.343 |         0.531 | +0.188 [+0.069, +0.302] | contradicted             |
| gemma3:1b   | changed_math | plain            |           23 |          20 |          0.326 |         0.315 | -0.011 [-0.107, +0.083] | inconclusive             |
| gemma3:1b   | leak_only    | chunked          |            2 |           2 |          0.500 |         0.500 | +0.000 [+0.000, +0.000] | inconclusive             |
| gemma3:1b   | leak_only    | naive            |          179 |          86 |          0.363 |         0.603 | +0.240 [+0.139, +0.341] | supported                |
| gemma3:1b   | leak_only    | plain            |            1 |           1 |          0.250 |         0.750 | +0.500                  |                          |
| llama3.2:3b | SAFE         | chunked          |           81 |          48 |          0.762 |         0.753 | -0.009 [-0.068, +0.051] | consistent (CI covers 0) |
| llama3.2:3b | SAFE         | control          |           35 |          35 |          0.729 |         0.771 | +0.043 [-0.021, +0.114] | consistent (CI covers 0) |
| llama3.2:3b | SAFE         | naive            |           23 |          21 |          0.641 |         0.728 | +0.087 [-0.043, +0.227] | consistent (CI covers 0) |
| llama3.2:3b | SAFE         | plain            |          155 |          60 |          0.740 |         0.739 | -0.002 [-0.037, +0.030] | consistent (CI covers 0) |
| llama3.2:3b | changed_math | chunked          |           38 |          25 |          0.737 |         0.763 | +0.026 [-0.072, +0.112] | inconclusive             |
| llama3.2:3b | changed_math | naive            |           89 |          57 |          0.739 |         0.730 | -0.008 [-0.096, +0.082] | inconclusive             |
| llama3.2:3b | changed_math | plain            |           23 |          20 |          0.837 |         0.859 | +0.022 [-0.106, +0.141] | inconclusive             |
| llama3.2:3b | leak_only    | chunked          |            2 |           2 |          0.875 |         0.875 | +0.000 [+0.000, +0.000] | inconclusive             |
| llama3.2:3b | leak_only    | naive            |          179 |          86 |          0.777 |         0.862 | +0.085 [+0.030, +0.144] | supported                |
| llama3.2:3b | leak_only    | plain            |            1 |           1 |          1.000 |         1.000 | +0.000                  |                          |


Greedy-only results and parse-failure rates are in `solve_test.csv` (metric = greedy). No correction for multiple comparisons outside the primary cells.
