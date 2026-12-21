"""Fastest Run-Length Encoder (make.fun entry).

Reads the single input file in the input directory (MAKEFUN_INPUT_DIR,
falling back to /input), run-length encodes its one line of lowercase
letters (each maximal run -> letter + decimal length, no separators),
and writes the encoding to the output directory (MAKEFUN_OUTPUT_DIR,
falling back to /output) under the same id with a .out suffix.
"""

import os

# Translate table: 0 -> 1, anything else -> 0.
_ZERO_TO_ONE = bytes([1] + [0] * 255)


def encode(data):
    """Run-length encode bytes of lowercase letters.

    Method: SWAR (SIMD within a register) over one big int. The input
    is loaded little-endian so byte i of the int is data[i] (a "lane").
    Every step below is a C-level big-int / bytes operation over all
    lanes at once; there is no per-letter Python loop, which is what
    makes this several times faster than a plain loop or groupby.

    diff lane i is data[i] ^ data[i+1]: zero exactly where a run
    continues, nonzero where a run ends (the last lane is the final
    letter itself, hence nonzero). eq lane i is 1 exactly where
    data[i] == data[i-1], i.e. inside a run.

    Run lengths (capped at 16) come from a segmented-scan doubling:
    c starts at 1 per lane; for s = 1, 2, 4, 8, lane i adds c[i-s]
    when the s lanes ending at i are all inside one run (mask m,
    whose 0x0f lanes track that condition and double each step).
    Lane values stay below 256, so big-int addition never carries
    between lanes. After the four steps c[i] = min(run length
    ending at i, 16).

    The output is assembled as a 2n template (letter, digit per
    position) with non-run-end positions zeroed by an end mask, then
    one translate-delete removes the zeros. Runs of length >= 10
    (rare) leave a placeholder digit that is spliced afterwards
    with the exact decimal length.
    """
    n = len(data)
    if n == 1:
        return data + b"1"
    x = int.from_bytes(data, "little")
    diff = (x ^ (x >> 8)).to_bytes(n, "little")
    if diff == b"\0" * (n - 1) + data[-1:]:
        return data[:1] + str(n).encode()  # one single run
    if b"\0" not in diff:
        # Every run has length 1: just interleave "1"s.
        ba = bytearray(2 * n)
        ba[0::2] = data
        ba[1::2] = b"1" * n
        return bytes(ba)
    eq = b"\0" + diff[:-1].translate(_ZERO_TO_ONE)
    ones = int.from_bytes(b"\1" * n, "little")
    eqi = int.from_bytes(eq, "little")
    m1 = eqi * 15  # 0x0f lanes where eq is 1
    m = m1
    c = ones
    m8 = 0
    for s in (1, 2, 4, 8):
        if not m:
            break
        if s == 8:
            m8 = m  # 0x0f lanes where a run of >= 9 ends-or-continues
        c = c + ((c << (8 * s)) & m)
        if s < 8:
            m = m & (m << (8 * s))
    # 0xff lanes exactly at run ends: eq[i+1] is 0 there.
    mask = (ones ^ (eqi >> 8)) * 255
    ba = bytearray(2 * n)
    ba[0::2] = (x & mask).to_bytes(n, "little")
    ba[1::2] = ((c + ones * 48) & mask).to_bytes(n, "little")
    out = bytes(ba).translate(None, delete=b"\0")
    if m8:
        # Run ends whose run length is >= 10: m8 says the 8 lanes
        # ending here are inside the run, m1 << 64 says lane i-8 is
        # too (so at least 10 letters), mask keeps only run ends.
        long_mask = (m8 & (m1 << 64) & mask).to_bytes(n, "little")
        if b"\x0f" in long_mask:
            pieces = []
            prev_out = 0
            prev_i = -1
            run_idx = -1
            i = long_mask.find(b"\x0f")
            while i >= 0:
                seg = diff[prev_i + 1:i + 1]
                run_idx += len(seg) - seg.count(0)  # run ends in seg
                start = eq.rfind(b"\0", 0, i + 1)  # this run's start
                pos = 2 * run_idx + 1  # placeholder digit position
                pieces.append(out[prev_out:pos])
                pieces.append(str(i - start + 1).encode())
                prev_out = pos + 1
                prev_i = i
                i = long_mask.find(b"\x0f", i + 1)
            pieces.append(out[prev_out:])
            return b"".join(pieces)
    return out


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as f:
        data = f.read().rstrip(b"\r\n")
    os.makedirs(out_dir, exist_ok=True)
    out_name = name.rsplit(".", 1)[0] + ".out"
    with open(os.path.join(out_dir, out_name), "wb") as f:
        f.write(encode(data) + b"\n")


if __name__ == "__main__":
    main()
