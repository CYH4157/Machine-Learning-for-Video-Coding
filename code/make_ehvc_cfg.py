"""Generate an EHVC test config for the three course test sequences (YUV420).

The repo's own config (cfg/dataset_config_rgb_allF_IP-1.json) is used as a
template, so the JSON layout matches whatever test.py expects. Only the
dataset classes are replaced by one class holding TestSeq1..3.

Usage (run inside WSL / Linux, from anywhere):
    python make_ehvc_cfg.py \
        --template /path/to/NEVC/NEVC-1.0-EHVC/cfg/dataset_config_rgb_allF_IP-1.json \
        --root /path/to/testseq_dir \
        --out  /path/to/NEVC/NEVC-1.0-EHVC/cfg/testseq_yuv420_IP-1.json

The sequence files are expected at <root>/<class_dir>/TestSeq1.yuv etc.
If the generated config does not load, run with --show_template to print
the template layout and adjust --src_type / --seq_suffix.
"""
import argparse
import copy
import json

SEQS = ["TestSeq1", "TestSeq2", "TestSeq3"]


def find_classes(cfg):
    """Return (parent_dict, key) of the dict that maps class name -> class cfg.

    A class cfg is recognised as a dict that has 'test' and a dict of
    sequences whose values contain 'width'/'height'/'frames'.
    """
    def is_class(v):
        return isinstance(v, dict) and "test" in v and any(
            isinstance(s, dict) and any(
                isinstance(q, dict) and "width" in q for q in s.values())
            for s in v.values() if isinstance(s, dict))

    def walk(d):
        if not isinstance(d, dict):
            return None
        for k, v in d.items():
            if isinstance(v, dict) and v and all(is_class(c) for c in v.values()):
                return d, k
            r = walk(v)
            if r:
                return r
        return None

    r = walk(cfg)
    if r is None:
        raise SystemExit("Cannot locate the class table in the template; "
                         "use --show_template and edit by hand.")
    return r


def seq_table_key(cls):
    for k, v in cls.items():
        if isinstance(v, dict) and any(isinstance(q, dict) and "width" in q for q in v.values()):
            return k
    raise SystemExit("Cannot locate the sequence table inside a class entry.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--root", help="test set root path (required unless --show_template)")
    ap.add_argument("--out", help="output config path (required unless --show_template)")
    ap.add_argument("--class_name", default="TestSeq")
    ap.add_argument("--class_dir", default="", help="sub-folder under root ('' = root itself)")
    ap.add_argument("--src_type", default="yuv420")
    ap.add_argument("--seq_suffix", default=".yuv",
                    help="appended to the sequence key; set '' if test.py adds .yuv itself")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--frames", type=int, default=120)
    ap.add_argument("--gop", type=int, default=-1,
                    help="intra period; -1 = only first frame intra (written as frames)")
    ap.add_argument("--show_template", action="store_true")
    args = ap.parse_args()

    with open(args.template) as f:
        cfg = json.load(f)

    parent, key = find_classes(cfg)
    classes = parent[key]
    tmpl_cls = copy.deepcopy(next(iter(classes.values())))
    sk = seq_table_key(tmpl_cls)
    tmpl_seq = next(iter(tmpl_cls[sk].values()))

    if args.show_template:
        print("class table key :", key)
        print("class template  :", json.dumps({k: v for k, v in tmpl_cls.items() if k != sk}, indent=2))
        print("sequence table  :", sk)
        print("sequence entry  :", json.dumps(tmpl_seq, indent=2))
        return
    if not args.root or not args.out:
        ap.error("--root and --out are required")

    # root path: replace any top-level string value that looks like a path placeholder
    for k, v in cfg.items():
        if isinstance(v, str) and "root" in k.lower():
            cfg[k] = args.root

    new_cls = tmpl_cls
    new_cls["test"] = 1
    if "src_type" in new_cls:
        new_cls["src_type"] = args.src_type
    for k in list(new_cls):
        if k not in ("test", "src_type", sk) and isinstance(new_cls[k], str):
            new_cls[k] = args.class_dir  # e.g. base_path
    gop = args.frames if args.gop == -1 else args.gop
    seqs = {}
    for s in SEQS:
        e = copy.deepcopy(tmpl_seq)
        e.update(width=args.width, height=args.height, frames=args.frames, gop=gop)
        seqs[s + args.seq_suffix] = e
    new_cls[sk] = seqs
    parent[key] = {args.class_name: new_cls}

    with open(args.out, "w") as f:
        json.dump(cfg, f, indent=4)
    print("wrote", args.out)
    print(json.dumps(cfg, indent=2))


if __name__ == "__main__":
    main()
