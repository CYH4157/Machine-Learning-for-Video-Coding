"""Rebuild TestSeq1..3.yuv from their public Xiph sources, exactly as the TA's
metadata.csv describes (source URL, frames [start, end), 1280x720 yuv420p),
and verify each result against the TA's SHA-256.

    python fetch_testseqs.py "FinalProject/Test Sequences/metadata.csv" out_dir

Only needed when copying the TA's 500 MB of YUV is impractical; the output is
byte-identical (checked with the SHA-256 in metadata.csv).
"""
import csv
import hashlib
import os
import sys
import urllib.request


def y4m_frames(path, w, h):
    """Yield raw yuv420p frames from a Y4M file."""
    fsize = w * h * 3 // 2
    with open(path, "rb") as f:
        header = f.readline()
        assert header.startswith(b"YUV4MPEG2"), "not a Y4M file"
        toks = header.split()
        assert b"W%d" % w in toks and b"H%d" % h in toks, header
        while True:
            line = f.readline()
            if not line:
                return
            assert line.startswith(b"FRAME"), line[:20]
            buf = f.read(fsize)
            if len(buf) < fsize:
                return
            yield buf


def main():
    meta, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    ok = True
    for r in csv.DictReader(open(meta, newline="")):
        dst = os.path.join(out, r["file"])
        src = os.path.join(out, "_src_" + r["source_filename"])
        if not os.path.exists(src):
            print("downloading", r["source_url"], flush=True)
            urllib.request.urlretrieve(r["source_url"], src + ".part")
            os.replace(src + ".part", src)
        w, h = int(r["width"]), int(r["height"])
        s, e = int(r["start_frame_inclusive"]), int(r["end_frame_exclusive"])
        sha = hashlib.sha256()
        n = 0
        with open(dst, "wb") as fo:
            for i, fr in enumerate(y4m_frames(src, w, h)):
                if i >= e:
                    break
                if i >= s:
                    fo.write(fr)
                    sha.update(fr)
                    n += 1
        good = sha.hexdigest() == r["sha256"]
        ok &= good
        print(f"{r['file']}: {n} frames, sha256 {'OK' if good else 'MISMATCH'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
