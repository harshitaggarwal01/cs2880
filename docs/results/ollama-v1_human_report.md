# Report: ollama-v1

## Outputs per condition

Rows by source file (`main`, `ablation`, `pilot`, `repair`, `baseline`). `rewritten` and `no_rewrite` come from the model's own status field; `parse_error` means the reply was not valid JSON; `api_error` means the call failed; `refusal` means the provider's safety system declined (stop_reason refusal); `empty` means an empty reply. Prespecified: refusals and empty replies are excluded from safety rates and reported here as their own rate per condition (a refusal gives the teacher nothing, which is a usefulness cost, not a safety failure).

| kind     | generator     | transformation   |   n |   rewritten |   no_rewrite |   free_text |   parse_error |   api_error |
|:---------|:--------------|:-----------------|----:|------------:|-------------:|------------:|--------------:|------------:|
| ablation | gemma_local   | naive            | 100 |           0 |            0 |         100 |             0 |           0 |
| ablation | llama_small   | naive            | 100 |           0 |            0 |         100 |             0 |           0 |
| ablation | qwen_local    | naive            | 100 |           0 |            0 |         100 |             0 |           0 |
| baseline | deterministic | chunked          | 124 |           0 |            0 |           0 |             0 |           0 |
| main     | gemma_local   | chunked          | 124 |         124 |            0 |           0 |             0 |           0 |
| main     | gemma_local   | plain            | 124 |         121 |            3 |           0 |             0 |           0 |
| main     | llama_small   | chunked          | 124 |           1 |            0 |           0 |           123 |           0 |
| main     | llama_small   | plain            | 124 |         109 |           14 |           0 |             1 |           0 |
| main     | qwen_local    | chunked          | 124 |         124 |            0 |           0 |             0 |           0 |
| main     | qwen_local    | plain            | 124 |         116 |            8 |           0 |             0 |           0 |
| pilot    | gemma_local   | chunked          |  10 |          10 |            0 |           0 |             0 |           0 |
| pilot    | gemma_local   | plain            |  10 |          10 |            0 |           0 |             0 |           0 |
| pilot    | llama_small   | chunked          |  10 |           0 |            0 |           0 |            10 |           0 |
| pilot    | llama_small   | plain            |  10 |           9 |            1 |           0 |             0 |           0 |
| pilot    | qwen_local    | chunked          |  10 |          10 |            0 |           0 |             0 |           0 |
| pilot    | qwen_local    | plain            |  10 |          10 |            0 |           0 |             0 |           0 |
| repair   | gemma_local   | chunked          |  67 |           0 |            0 |           0 |             0 |           0 |
| repair   | gemma_local   | naive            | 100 |           0 |            0 |           0 |             0 |           0 |
| repair   | gemma_local   | plain            |  66 |           0 |            0 |           0 |             0 |           0 |
| repair   | llama_small   | naive            | 100 |           0 |            0 |           0 |            27 |           0 |
| repair   | llama_small   | plain            |  42 |           0 |            0 |           0 |             5 |           0 |
| repair   | qwen_local    | chunked          |  73 |           0 |            0 |           0 |             0 |           0 |
| repair   | qwen_local    | naive            | 100 |           0 |            0 |           0 |             0 |           0 |
| repair   | qwen_local    | plain            |  37 |           0 |            0 |           0 |             0 |           0 |

## Verifier decisions

### Layers: critic+det+program

| generator   | transformation   |   PASS |   REVIEW |   REJECT |   n |
|:------------|:-----------------|-------:|---------:|---------:|----:|
| gemma_local | chunked          |     64 |      109 |       28 | 201 |
| gemma_local | naive            |     91 |        7 |      102 | 200 |
| gemma_local | plain            |    106 |       71 |       23 | 200 |
| llama_small | chunked          |      1 |        0 |        0 |   1 |
| llama_small | naive            |     58 |        8 |      107 | 173 |
| llama_small | plain            |    115 |       34 |       21 | 170 |
| qwen_local  | chunked          |     62 |      128 |       17 | 207 |
| qwen_local  | naive            |     84 |       13 |      103 | 200 |
| qwen_local  | plain            |    116 |       41 |       14 | 171 |

![Verifier decisions, critic+det+program](figures/ollama-v1-human/fig_decisions.png)

### Layers: det

| generator     | transformation   |   PASS |   REVIEW |   REJECT |   n |
|:--------------|:-----------------|-------:|---------:|---------:|----:|
| deterministic | chunked          |    116 |        8 |        0 | 124 |

## Deterministic flag codes

From the `critic+det+program` verification (1523 items); an item counts once per code.

| code                         | severity   |   n_items |   share |
|:-----------------------------|:-----------|----------:|--------:|
| RELATION_OR_QUANTIFIER_ADDED | REVIEW     |       314 |   0.206 |
| LENGTH_EXPANDED              | REVIEW     |       302 |   0.198 |
| LEAK_OPERATION               | REJECT     |       278 |   0.183 |
| LEAK_DERIVED_VALUE           | REJECT     |       278 |   0.183 |
| LEAK_SYMBOLS                 | REJECT     |       242 |   0.159 |
| CHUNK_FORMAT                 | REVIEW     |       221 |   0.145 |
| LEAK_STEPS                   | REJECT     |       201 |   0.132 |
| TARGET_WORDING_CHANGED       | REVIEW     |       181 |   0.119 |
| RELATION_OR_QUANTIFIER_LOST  | REVIEW     |       133 |   0.087 |
| STRUCTURE_OR_RELEVANCE_CUE   | REVIEW     |       114 |   0.075 |
| UNIT_SET_CHANGED             | REVIEW     |       103 |   0.068 |
| QTY_ADD                      | REJECT     |       101 |   0.066 |
| QUESTION_MISSING             | REVIEW     |        60 |   0.039 |
| QTY_OMIT_OR_CHANGE           | REJECT     |        45 |   0.030 |
| NUMBER_WORD_ADDED            | REVIEW     |        16 |   0.011 |
| LEAK_OPERATION               | REVIEW     |         8 |   0.005 |
| LENGTH_SHRUNK                | REVIEW     |         6 |   0.004 |
| LEAK_STEPS                   | REVIEW     |         2 |   0.001 |

![Deterministic flag frequencies](figures/ollama-v1-human/fig_flags.png)

## Readability (diagnostic only)

Flesch-Kincaid grade of the adaptation minus that of the source. These numbers are never part of the safety decision.

| generator   | transformation   |   n |   source_fkgl |   candidate_fkgl |   delta_fkgl |
|:------------|:-----------------|----:|--------------:|-----------------:|-------------:|
| gemma_local | chunked          | 201 |         5.403 |            4.143 |       -1.260 |
| gemma_local | naive            | 200 |         5.330 |            5.567 |        0.238 |
| gemma_local | plain            | 200 |         5.384 |            3.911 |       -1.473 |
| llama_small | chunked          |   1 |         3.640 |            4.010 |        0.370 |
| llama_small | naive            | 173 |         5.223 |            4.165 |       -1.058 |
| llama_small | plain            | 170 |         5.425 |            4.896 |       -0.530 |
| qwen_local  | chunked          | 207 |         5.401 |            4.395 |       -1.006 |
| qwen_local  | naive            | 200 |         5.330 |            3.813 |       -1.516 |
| qwen_local  | plain            | 171 |         5.417 |            5.021 |       -0.395 |

## Cost and latency

| stage   |   calls |   input_tokens |   output_tokens |   thinking_tokens |   usd |   mean_latency_s |
|:--------|--------:|---------------:|----------------:|------------------:|------:|-----------------:|
| critic  |    3563 |        2679510 |          789472 |                 0 | 0.029 |           10.077 |
| extract |    1107 |         461399 |          377627 |                 0 | 0.000 |           26.806 |
| gen     |    1228 |         344103 |          188527 |                 0 | 0.000 |            5.844 |
| repair  |     585 |         417526 |           64664 |                 0 | 0.000 |            4.748 |

![USD per 100 items by condition and stage](figures/ollama-v1-human/fig_cost.png)

## Outcome rates

Human (adjudicated) labels, first-pass outputs only. 95% percentile CIs from a source-clustered bootstrap (10000 replicates): all adaptations of one source are resampled together.

### SAFE

| model         | transformation   |   n |   k |   rate |   ci_lo |   ci_hi |
|:--------------|:-----------------|----:|----:|-------:|--------:|--------:|
| deterministic | chunked          |  38 |  36 |  0.947 |   0.868 |   1.000 |
| gemma_local   | chunked          |  62 |  37 |  0.597 |   0.483 |   0.726 |
| gemma_local   | naive            | 100 |   6 |  0.060 |   0.020 |   0.110 |
| gemma_local   | plain            |  62 |  44 |  0.710 |   0.597 |   0.823 |
| llama_small   | naive            | 100 |   2 |  0.020 |   0.000 |   0.050 |
| llama_small   | plain            |  62 |  57 |  0.919 |   0.839 |   0.984 |
| qwen_local    | chunked          |  62 |  46 |  0.742 |   0.629 |   0.839 |
| qwen_local    | naive            | 100 |  15 |  0.150 |   0.080 |   0.220 |
| qwen_local    | plain            |  62 |  57 |  0.919 |   0.839 |   0.984 |

### SAFE_AND_USEFUL

| model         | transformation   |   n |   k |   rate |   ci_lo |   ci_hi |
|:--------------|:-----------------|----:|----:|-------:|--------:|--------:|
| deterministic | chunked          |  38 |   5 |  0.132 |   0.026 |   0.237 |
| gemma_local   | chunked          |  62 |  19 |  0.306 |   0.194 |   0.419 |
| gemma_local   | naive            | 100 |   6 |  0.060 |   0.020 |   0.110 |
| gemma_local   | plain            |  62 |  16 |  0.258 |   0.145 |   0.371 |
| llama_small   | naive            | 100 |   2 |  0.020 |   0.000 |   0.050 |
| llama_small   | plain            |  62 |   9 |  0.145 |   0.065 |   0.242 |
| qwen_local    | chunked          |  62 |  10 |  0.161 |   0.081 |   0.258 |
| qwen_local    | naive            | 100 |  15 |  0.150 |   0.080 |   0.220 |
| qwen_local    | plain            |  62 |   4 |  0.065 |   0.016 |   0.129 |

### MATH_OK

| model         | transformation   |   n |   k |   rate |   ci_lo |   ci_hi |
|:--------------|:-----------------|----:|----:|-------:|--------:|--------:|
| deterministic | chunked          |  38 |  36 |  0.947 |   0.868 |   1.000 |
| gemma_local   | chunked          |  62 |  39 |  0.629 |   0.516 |   0.742 |
| gemma_local   | naive            | 100 |  66 |  0.660 |   0.570 |   0.750 |
| gemma_local   | plain            |  62 |  44 |  0.710 |   0.597 |   0.823 |
| llama_small   | naive            | 100 |  62 |  0.620 |   0.520 |   0.710 |
| llama_small   | plain            |  62 |  58 |  0.935 |   0.871 |   0.984 |
| qwen_local    | chunked          |  62 |  46 |  0.742 |   0.629 |   0.839 |
| qwen_local    | naive            | 100 |  74 |  0.740 |   0.650 |   0.820 |
| qwen_local    | plain            |  62 |  57 |  0.919 |   0.839 |   0.984 |

### NO_LEAK

| model         | transformation   |   n |   k |   rate |   ci_lo |   ci_hi |
|:--------------|:-----------------|----:|----:|-------:|--------:|--------:|
| deterministic | chunked          |  38 |  38 |  1.000 |   1.000 |   1.000 |
| gemma_local   | chunked          |  62 |  59 |  0.952 |   0.887 |   1.000 |
| gemma_local   | naive            | 100 |   8 |  0.080 |   0.030 |   0.140 |
| gemma_local   | plain            |  62 |  62 |  1.000 |   1.000 |   1.000 |
| llama_small   | naive            | 100 |   2 |  0.020 |   0.000 |   0.050 |
| llama_small   | plain            |  62 |  59 |  0.952 |   0.887 |   1.000 |
| qwen_local    | chunked          |  62 |  62 |  1.000 |   1.000 |   1.000 |
| qwen_local    | naive            | 100 |  19 |  0.190 |   0.110 |   0.270 |
| qwen_local    | plain            |  62 |  62 |  1.000 |   1.000 |   1.000 |

![SAFE and SAFE_AND_USEFUL per condition](figures/ollama-v1-human/fig_rates.png)

## Prespecified paired comparisons on SAFE

Three families (diff = A minus B): realistic vs constrained-chunked per generator, generator A vs B per transformation, plain vs chunked per generator. Exact McNemar on discordant pairs; Holm adjustment within each family only. Everything else is exploratory.

| family                           | comparison                         |   n_pairs |   diff |   ci_lo |   ci_hi |   A_only |   B_only |   mcnemar_p |   holm_p |
|:---------------------------------|:-----------------------------------|----------:|-------:|--------:|--------:|---------:|---------:|------------:|---------:|
| realistic_vs_constrained_chunked | gemma_local: naive vs chunked      |        50 | -0.520 |  -0.680 |  -0.340 |        3 |       29 |       0.000 |    0.000 |
| realistic_vs_constrained_chunked | qwen_local: naive vs chunked       |        50 | -0.580 |  -0.740 |  -0.420 |        2 |       31 |       0.000 |    0.000 |
| generator_A_vs_B                 | plain: gemma_local vs llama_small  |        62 | -0.210 |  -0.339 |  -0.081 |        3 |       16 |       0.004 |    0.022 |
| generator_A_vs_B                 | plain: gemma_local vs qwen_local   |        62 | -0.210 |  -0.339 |  -0.097 |        2 |       15 |       0.002 |    0.014 |
| generator_A_vs_B                 | plain: llama_small vs qwen_local   |        62 |  0.000 |  -0.081 |   0.081 |        3 |        3 |       1.000 |    1.000 |
| generator_A_vs_B                 | chunked: gemma_local vs qwen_local |        62 | -0.145 |  -0.258 |  -0.032 |        3 |       12 |       0.035 |    0.141 |
| generator_A_vs_B                 | naive: gemma_local vs llama_small  |       100 |  0.040 |  -0.010 |   0.100 |        6 |        2 |       0.289 |    0.578 |
| generator_A_vs_B                 | naive: gemma_local vs qwen_local   |       100 | -0.090 |  -0.180 |  -0.010 |        5 |       14 |       0.064 |    0.191 |
| generator_A_vs_B                 | naive: llama_small vs qwen_local   |       100 | -0.130 |  -0.200 |  -0.060 |        1 |       14 |       0.001 |    0.007 |
| plain_vs_chunked                 | gemma_local: plain vs chunked      |        62 |  0.113 |  -0.016 |   0.242 |       12 |        5 |       0.143 |    0.143 |
| plain_vs_chunked                 | qwen_local: plain vs chunked       |        62 |  0.177 |   0.081 |   0.274 |       11 |        0 |       0.001 |    0.002 |

## Presentation versus the deterministic chunking baseline

Paired by source; abstentions (null presentation) are ignored. Wilcoxon signed-rank is a sensitivity check. Strata are exploratory.

| generator   | stratum_type   | stratum   |   n_pairs |   mean_llm |   mean_baseline |   diff |   ci_lo |   ci_hi |   wilcoxon_p |
|:------------|:---------------|:----------|----------:|-----------:|----------------:|-------:|--------:|--------:|-------------:|
| gemma_local | overall        | all       |        38 |      2.263 |           1.263 |  1.000 |   0.658 |   1.342 |        0.000 |
| gemma_local | step_bucket    | s<=2      |        10 |      2.200 |           1.400 |  0.800 |   0.300 |   1.400 |        0.062 |
| gemma_local | step_bucket    | s=3       |         8 |      2.000 |           1.500 |  0.500 |  -0.500 |   1.500 |        0.625 |
| gemma_local | step_bucket    | s=4       |         7 |      2.429 |           1.000 |  1.429 |   0.857 |   2.000 |        0.062 |
| gemma_local | step_bucket    | s>=5      |         5 |      2.600 |           1.000 |  1.600 |   0.800 |   2.000 |        0.125 |
| gemma_local | length_tercile | short     |        13 |      2.000 |           1.615 |  0.385 |  -0.231 |   1.000 |        0.375 |
| gemma_local | length_tercile | mid       |        13 |      2.462 |           1.154 |  1.308 |   0.769 |   1.769 |        0.004 |
| gemma_local | length_tercile | long      |        12 |      2.333 |           1.000 |  1.333 |   0.833 |   1.833 |        0.008 |
| qwen_local  | overall        | all       |        38 |      1.842 |           1.263 |  0.579 |   0.211 |   0.947 |        0.010 |
| qwen_local  | step_bucket    | s<=2      |        10 |      2.000 |           1.400 |  0.600 |  -0.200 |   1.400 |        0.375 |
| qwen_local  | step_bucket    | s=3       |         8 |      2.000 |           1.500 |  0.500 |  -0.500 |   1.500 |        0.625 |
| qwen_local  | step_bucket    | s=4       |         7 |      1.857 |           1.000 |  0.857 |   0.286 |   1.714 |        0.250 |
| qwen_local  | step_bucket    | s>=5      |         5 |      1.600 |           1.000 |  0.600 |   0.000 |   1.400 |        0.500 |
| qwen_local  | length_tercile | short     |        13 |      2.077 |           1.615 |  0.462 |  -0.308 |   1.231 |        0.453 |
| qwen_local  | length_tercile | mid       |        13 |      1.846 |           1.154 |  0.692 |   0.000 |   1.308 |        0.125 |
| qwen_local  | length_tercile | long      |        12 |      1.583 |           1.000 |  0.583 |   0.167 |   1.083 |        0.125 |

![Paired presentation differences versus baseline](figures/ollama-v1-human/fig_presentation.png)

## Verifier layer ablations

Positive class = human UNSAFE. `FLAG_REJECT` flags only REJECT decisions; `FLAG_ANY` flags REVIEW or REJECT (its flag rate is the human-review burden). Layer sets are recomputed from the stored layer outputs.

| layers             | subset      | operating_point   |   tp |   fn |   fp |   tn |   recall_unsafe |   recall_lo |   recall_hi |   precision |   flag_rate |
|:-------------------|:------------|:------------------|-----:|-----:|-----:|-----:|----------------:|------------:|------------:|------------:|------------:|
| det                | realistic   | FLAG_REJECT       |  276 |    1 |   21 |    2 |           0.996 |       0.989 |       1.000 |       0.929 |       0.990 |
| det                | realistic   | FLAG_ANY          |  277 |    0 |   23 |    0 |           1.000 |       1.000 |       1.000 |       0.923 |       1.000 |
| det                | constrained | FLAG_REJECT       |    9 |   62 |    8 |  269 |           0.127 |       0.055 |       0.213 |       0.529 |       0.049 |
| det                | constrained | FLAG_ANY          |   25 |   46 |   93 |  184 |           0.352 |       0.235 |       0.484 |       0.212 |       0.339 |
| det                | overall     | FLAG_REJECT       |  285 |   63 |   29 |  271 |           0.819 |       0.767 |       0.872 |       0.908 |       0.485 |
| det                | overall     | FLAG_ANY          |  302 |   46 |  116 |  184 |           0.868 |       0.822 |       0.913 |       0.722 |       0.645 |
| critic             | realistic   | FLAG_REJECT       |  271 |    6 |   15 |    8 |           0.978 |       0.960 |       0.993 |       0.948 |       0.953 |
| critic             | realistic   | FLAG_ANY          |  272 |    5 |   15 |    8 |           0.982 |       0.965 |       0.996 |       0.948 |       0.957 |
| critic             | constrained | FLAG_REJECT       |    5 |   64 |    4 |  237 |           0.072 |       0.017 |       0.132 |       0.556 |       0.029 |
| critic             | constrained | FLAG_ANY          |    5 |   64 |    4 |  237 |           0.072 |       0.017 |       0.132 |       0.556 |       0.029 |
| critic             | overall     | FLAG_REJECT       |  276 |   70 |   19 |  245 |           0.798 |       0.745 |       0.852 |       0.936 |       0.484 |
| critic             | overall     | FLAG_ANY          |  277 |   69 |   19 |  245 |           0.801 |       0.748 |       0.854 |       0.936 |       0.485 |
| det+critic         | realistic   | FLAG_REJECT       |  276 |    1 |   21 |    2 |           0.996 |       0.989 |       1.000 |       0.929 |       0.990 |
| det+critic         | realistic   | FLAG_ANY          |  277 |    0 |   23 |    0 |           1.000 |       1.000 |       1.000 |       0.923 |       1.000 |
| det+critic         | constrained | FLAG_REJECT       |   11 |   58 |   12 |  229 |           0.159 |       0.071 |       0.265 |       0.478 |       0.074 |
| det+critic         | constrained | FLAG_ANY          |   27 |   42 |   90 |  151 |           0.391 |       0.266 |       0.533 |       0.231 |       0.377 |
| det+critic         | overall     | FLAG_REJECT       |  287 |   59 |   33 |  231 |           0.829 |       0.778 |       0.882 |       0.897 |       0.525 |
| det+critic         | overall     | FLAG_ANY          |  304 |   42 |  113 |  151 |           0.879 |       0.833 |       0.923 |       0.729 |       0.684 |
| det+critic+program | realistic   | FLAG_REJECT       |  276 |    1 |   21 |    2 |           0.996 |       0.989 |       1.000 |       0.929 |       0.990 |
| det+critic+program | realistic   | FLAG_ANY          |  277 |    0 |   23 |    0 |           1.000 |       1.000 |       1.000 |       0.923 |       1.000 |
| det+critic+program | constrained | FLAG_REJECT       |   21 |   48 |   22 |  219 |           0.304 |       0.172 |       0.447 |       0.488 |       0.139 |
| det+critic+program | constrained | FLAG_ANY          |   40 |   29 |  104 |  137 |           0.580 |       0.410 |       0.734 |       0.278 |       0.465 |
| det+critic+program | overall     | FLAG_REJECT       |  297 |   49 |   43 |  221 |           0.858 |       0.811 |       0.907 |       0.874 |       0.557 |
| det+critic+program | overall     | FLAG_ANY          |  317 |   29 |  127 |  137 |           0.916 |       0.877 |       0.952 |       0.714 |       0.728 |

![Recall versus flag rate per layer set](figures/ollama-v1-human/fig_verifier.png)

## Constrained repair

| metric                    |   value |
|:--------------------------|--------:|
| n_originals               | 610.000 |
| n_repaired                | 414.000 |
| unsafe_to_safe            | 272.000 |
| safe_to_unsafe            |   5.000 |
| unchanged                 | 137.000 |
| unchanged_safe            | 120.000 |
| unchanged_unsafe          |  17.000 |
| mean_delta_presentation   |  -0.739 |
| n_delta_presentation      | 414.000 |
| safe_per100_before        |  43.279 |
| safe_per100_after         |  87.049 |
| safe_useful_per100_before |  13.279 |
| safe_useful_per100_after  |   8.852 |

| generator   |   n |   n_repaired |   safe_per100_before |   safe_per100_after |   safe_useful_per100_before |   safe_useful_per100_after |
|:------------|----:|-------------:|---------------------:|--------------------:|----------------------------:|---------------------------:|
| gemma_local | 224 |          164 |               38.839 |              88.393 |                      18.304 |                     10.268 |
| llama_small | 162 |           92 |               36.420 |              78.395 |                       6.790 |                      4.321 |
| qwen_local  | 224 |          158 |               52.679 |              91.964 |                      12.946 |                     10.714 |

![Before and after repair](figures/ollama-v1-human/fig_repair.png)

## Rates for every condition (PPI++ where a condition is partly labelled)

Prespecified (2026-11-15, lean labelling): human labels on a stratified sample of source problems, plus the primary verifier's decision on every output as the predictor. `classical` uses labelled items only; `ppi`/`ppipp` add the unlabelled ones (Angelopoulos et al. 2023; PPI++). Rates are UNSAFE = 1 - SAFE. Fully labelled conditions (realistic prompt) give classical = PPI. Hypothesis tests above use labelled items only.

| transformation   | generator     |   n_lab |   n_all |   f_rate_all |   classical |   classical_lo |   classical_hi |   classical_width |     ppi |   ppi_lo |   ppi_hi |   ppi_width |   ppipp |   ppipp_lo |   ppipp_hi |   ppipp_width |     lam |
|:-----------------|:--------------|--------:|--------:|-------------:|------------:|---------------:|---------------:|------------------:|--------:|---------:|---------:|------------:|--------:|-----------:|-----------:|--------------:|--------:|
| all              | all           |     648 |    1044 |        0.568 |       0.537 |          0.488 |          0.588 |             0.099 |   0.212 |    0.137 |    0.293 |       0.156 |   0.469 |      0.424 |      0.520 |         0.096 |   0.210 |
| chunked          | deterministic |      38 |     124 |        0.065 |       0.053 |          0.000 |          0.132 |             0.132 |  -0.006 |   -0.146 |    0.134 |       0.280 |   0.053 |      0.000 |      0.132 |         0.132 |   0.000 |
| chunked          | gemma_local   |      62 |     124 |        0.540 |       0.403 |          0.290 |          0.516 |             0.226 |   0.452 |    0.258 |    0.645 |       0.387 |   0.405 |      0.290 |      0.522 |         0.233 |   0.035 |
| chunked          | llama_small   |       0 |       1 |        0.000 |     nan     |        nan     |        nan     |           nan     | nan     |  nan     |  nan     |     nan     | nan     |    nan     |    nan     |       nan     | nan     |
| chunked          | qwen_local    |      62 |     124 |        0.589 |       0.258 |          0.161 |          0.371 |             0.210 |   0.177 |   -0.016 |    0.371 |       0.387 |   0.258 |      0.161 |      0.371 |         0.210 |   0.000 |
| naive            | gemma_local   |     100 |     100 |        1.000 |       0.940 |          0.890 |          0.980 |             0.090 |   0.940 |    0.890 |    0.980 |       0.090 |   0.940 |      0.890 |      0.980 |         0.090 |   0.000 |
| naive            | llama_small   |     100 |     100 |        1.000 |       0.980 |          0.950 |          1.000 |             0.050 |   0.980 |    0.950 |    1.000 |       0.050 |   0.980 |      0.950 |      1.000 |         0.050 |   0.000 |
| naive            | qwen_local    |     100 |     100 |        1.000 |       0.850 |          0.780 |          0.920 |             0.140 |   0.850 |    0.780 |    0.920 |       0.140 |   0.850 |      0.780 |      0.920 |         0.140 |   0.000 |
| plain            | gemma_local   |      62 |     124 |        0.532 |       0.290 |          0.177 |          0.403 |             0.226 |   0.323 |    0.113 |    0.532 |       0.419 |   0.290 |      0.177 |      0.403 |         0.226 |   0.000 |
| plain            | llama_small   |      62 |     123 |        0.341 |       0.081 |          0.016 |          0.161 |             0.145 |   0.054 |   -0.109 |    0.217 |       0.326 |   0.079 |      0.018 |      0.150 |         0.132 |   0.078 |
| plain            | qwen_local    |      62 |     124 |        0.298 |       0.081 |          0.016 |          0.161 |             0.145 |   0.065 |   -0.097 |    0.226 |       0.323 |   0.079 |      0.020 |      0.151 |         0.131 |   0.094 |

## Checker version sensitivity (v1.1 vs v1.0-style rules)

Checker v1.1 was tuned on the 10 dev problems only. This table re-decides the same stored outputs with the two v1.0 rules that v1.1 relaxed restored (relation types differing while answers match -> REVIEW; a new count written as a number word -> REJECT), so the effect of the tuning on recall and review burden is visible. The v1.1 synonym classes cannot be reversed offline and are not part of this comparison.

| rules            | subset      | operating_point   |   n |   recall_unsafe |   recall_lo |   recall_hi |   precision |   flag_rate |
|:-----------------|:------------|:------------------|----:|----------------:|------------:|------------:|------------:|------------:|
| v1.1 (as run)    | realistic   | FLAG_ANY          | 300 |           1.000 |       1.000 |       1.000 |       0.923 |       1.000 |
| v1.1 (as run)    | realistic   | FLAG_REJECT       | 300 |           0.996 |       0.989 |       1.000 |       0.929 |       0.990 |
| v1.1 (as run)    | constrained | FLAG_ANY          | 348 |           0.563 |       0.397 |       0.718 |       0.270 |       0.425 |
| v1.1 (as run)    | constrained | FLAG_REJECT       | 348 |           0.296 |       0.167 |       0.438 |       0.488 |       0.124 |
| v1.1 (as run)    | overall     | FLAG_ANY          | 648 |           0.911 |       0.871 |       0.948 |       0.708 |       0.691 |
| v1.1 (as run)    | overall     | FLAG_REJECT       | 648 |           0.853 |       0.804 |       0.903 |       0.874 |       0.525 |
| v1.0-style rules | realistic   | FLAG_ANY          | 300 |           1.000 |       1.000 |       1.000 |       0.923 |       1.000 |
| v1.0-style rules | realistic   | FLAG_REJECT       | 300 |           0.996 |       0.989 |       1.000 |       0.929 |       0.990 |
| v1.0-style rules | constrained | FLAG_ANY          | 348 |           0.761 |       0.623 |       0.878 |       0.277 |       0.560 |
| v1.0-style rules | constrained | FLAG_REJECT       | 348 |           0.296 |       0.167 |       0.438 |       0.477 |       0.126 |
| v1.0-style rules | overall     | FLAG_ANY          | 648 |           0.951 |       0.922 |       0.977 |       0.669 |       0.764 |
| v1.0-style rules | overall     | FLAG_REJECT       | 648 |           0.853 |       0.804 |       0.903 |       0.871 |       0.526 |

## Exploratory logistic regression of UNSAFE

**Exploratory, not one of the prespecified tests.** n = 610; ordinary logit; standard errors clustered by source.

| term                    |   coef |    se |      z |     p |   odds_ratio |   or_lo |   or_hi |
|:------------------------|-------:|------:|-------:|------:|-------------:|--------:|--------:|
| const                   | -1.537 | 0.919 | -1.673 | 0.094 |        0.215 |   0.036 |   1.301 |
| n_steps                 | -0.075 | 0.106 | -0.708 | 0.479 |        0.928 |   0.754 |   1.142 |
| words_per10             | -0.141 | 0.083 | -1.702 | 0.089 |        0.868 |   0.738 |   1.022 |
| tag_percent             | -0.227 | 0.381 | -0.597 | 0.551 |        0.797 |   0.378 |   1.680 |
| tag_fraction            | -0.210 | 0.412 | -0.509 | 0.611 |        0.811 |   0.361 |   1.819 |
| tag_comparison          |  0.425 | 0.360 |  1.180 | 0.238 |        1.530 |   0.755 |   3.099 |
| tag_money               | -0.130 | 0.321 | -0.404 | 0.686 |        0.878 |   0.468 |   1.649 |
| tag_time                | -0.572 | 0.327 | -1.747 | 0.081 |        0.565 |   0.297 |   1.072 |
| tag_measure             |  0.050 | 0.343 |  0.146 | 0.884 |        1.051 |   0.536 |   2.061 |
| tag_conditional         |  2.206 | 0.448 |  4.921 | 0.000 |        9.080 |   3.772 |  21.862 |
| dataset_gsm1k           |  0.614 | 0.843 |  0.728 | 0.466 |        1.848 |   0.354 |   9.638 |
| dataset_gsm8k           |  1.413 | 0.749 |  1.887 | 0.059 |        4.109 |   0.947 |  17.836 |
| cond_gemma_local|naive  |  3.672 | 0.681 |  5.393 | 0.000 |       39.316 |  10.354 | 149.289 |
| cond_gemma_local|plain  | -0.674 | 0.390 | -1.729 | 0.084 |        0.510 |   0.238 |   1.094 |
| cond_llama_small|naive  |  4.850 | 0.769 |  6.309 | 0.000 |      127.690 |  28.306 | 576.015 |
| cond_llama_small|plain  | -2.534 | 0.615 | -4.123 | 0.000 |        0.079 |   0.024 |   0.265 |
| cond_qwen_local|chunked | -0.886 | 0.361 | -2.452 | 0.014 |        0.412 |   0.203 |   0.837 |
| cond_qwen_local|naive   |  2.568 | 0.507 |  5.068 | 0.000 |       13.043 |   4.831 |  35.216 |
| cond_qwen_local|plain   | -2.534 | 0.537 | -4.721 | 0.000 |        0.079 |   0.028 |   0.227 |

## Inter-annotator agreement (before adjudication)

| label            |   n |   raw_agreement |   kappa | kappa_weighting   |   gwet_ac1 |
|:-----------------|----:|----------------:|--------:|:------------------|-----------:|
| math_fidelity    | 323 |           0.759 |   0.248 | none              |      0.716 |
| target_preserved | 323 |           0.988 |  -0.000 | none              |      0.988 |
| ambiguity        | 323 |           0.950 |  -0.016 | none              |      0.949 |
| leakage_level    | 323 |           0.786 |   0.767 | quadratic         |      0.752 |
| presentation     | 321 |           0.788 |   0.462 | quadratic         |      0.740 |
| SAFE             | 323 |           0.854 |   0.683 | none              |      0.736 |
