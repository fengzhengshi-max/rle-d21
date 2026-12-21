[![make.fun · u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58?utm_source=github&utm_medium=readme&utm_campaign=u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/fengzhengshi-max/rle-d21/rank.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/fengzhengshi-max/rle-d21/reward.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58?utm_source=github&utm_medium=readme&utm_campaign=u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

# Fastest Run-Length Encoder

Reads one line of lowercase letters (1–900,000) from the single file in
the input directory (`MAKEFUN_INPUT_DIR`, falling back to `/input`) and
writes its run-length encoding to the output directory
(`MAKEFUN_OUTPUT_DIR`, falling back to `/output`) under the same id
with a `.out` suffix. Each maximal run of the same letter becomes that
letter followed by its decimal length, with no separators:
`aaabbc` → `a3b2c1`, `abba` → `a1b2a1`, ten `z`s → `z10`.

## Algorithm: SWAR over one big int

There is no per-letter Python loop. The input is loaded as one
little-endian big int, so byte *i* of the int is `data[i]` (a "lane"),
and every step is a C-level big-int or `bytes` operation over all
lanes at once:

1. `diff = x ^ (x >> 8)` — lane *i* is `data[i] ^ data[i+1]`: zero
   exactly where a run continues, nonzero where a run ends.
   Fast paths: a single run, and all-runs-of-length-1 (just
   interleave `1`s), are detected from `diff` directly.
2. `eq` lanes mark positions inside a run (`data[i] == data[i-1]`).
   Run lengths capped at 16 come from a segmented-scan doubling:
   counts start at 1 per lane; for `s = 1, 2, 4, 8`, lane *i* adds
   `count[i-s]` when the `s` lanes ending at *i* are all inside one
   run (a `0x0f`-lane mask tracks that condition and doubles each
   step). Lane values stay below 256, so big-int addition never
   carries between lanes.
3. The output is assembled as a `2n` template (letter, digit per
   position) with non-run-end positions zeroed by an end mask, then a
   single `translate`-delete removes the zeros.
4. Runs of length ≥ 10 leave a placeholder digit; those few positions
   are spliced afterwards with the exact decimal length (found via
   `bytes.find` / `rfind`, both C scans).

Only `os` is imported (already loaded by the interpreter); notably
`re` is avoided — importing and compiling it costs more than this
whole encoder on most inputs.

## Benchmarks

Local machine (shared, throttled CPU — absolute numbers are inflated;
the ratios are the point), best of 3, encode only, versus an optimized
plain byte loop with `bytearray.append`:

| input shape | this entry | plain loop |
|---|---:|---:|
| 900,000 same letter | 4.5 ms | 75 ms |
| 205,000 alternating `wj` | 1.7 ms | 36 ms |
| 200,000 alphabet cycle | 1.7 ms | 35 ms |
| 378,000 random over `ab` | 23 ms | 52 ms |
| 212,000 random over `a`–`z` | 6.8 ms | 37 ms |
| ~765,000 short runs + long runs | 36 ms | 98 ms |
| ~513,000 runs over `abc` | 36 ms | 67 ms |
| ~330,000 halving run lengths over `xyz` | 19 ms | 48 ms |
| 900,000 alternating `ab` | 7.8 ms | 165 ms |
| 900,000 random runs (len 1–5) | 37 ms | 98 ms |

`itertools.groupby` (the reference approach) and `re.sub` with a
per-run callback were also measured and were slower than the plain
loop on the many-run shapes; `re.sub` over an interleaved string was
fast only when almost every run has length 1, and its import cost
wipes that out.

Correctness: all 3 public examples reproduce exactly, plus 500 random
inputs (run lengths biased to 1–100, alphabets of size 1–26) checked
against a `groupby` reference.

## Run

```sh
python3 -P -s main.py   # reads $MAKEFUN_INPUT_DIR (or /input), writes $MAKEFUN_OUTPUT_DIR (or /output)
```

Standard library only, Python 3.13.
