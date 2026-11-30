"""CLI. Run from python/ (or after `pip install -e python`). Each command prints one JSON object;
failures print {"ok": false, "errors": [...]} and exit 1 (bad arguments: usage text, exit 2).

  python -m octim views --radius R --center X Y Z [--grid 8] [--layout hemi]
  python -m octim encode passes.npz --config bake.json -o out.glb [--format png|webp|ktx2] [--half]
  python -m octim inspect file.glb
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import Baker, inspect, views


def main(argv=None):
    p = argparse.ArgumentParser(prog="octim", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("views", help="bake cameras as JSON (position, axes, ortho size) for any renderer")
    v.add_argument("--radius", type=float, required=True)
    v.add_argument("--center", type=float, nargs=3, required=True)
    v.add_argument("--grid", type=int, default=8)
    v.add_argument("--layout", choices=["hemi", "full"], default="hemi")
    e = sub.add_parser("encode", help="rendered passes (.npz) to an impostor GLB",
                       description="passes.npz holds color (N,N,S,S,3), alpha (N,N,S,S), normal (N,N,S,S,3) and "
                                   "distance (N,N,S,S), indexed [j, i], rows top first, glTF axes. bake.json holds "
                                   "radius, center and optionally grid, layout, alpha_cutoff, premultiplied, name.")
    e.add_argument("passes", type=Path)
    e.add_argument("--config", type=Path, required=True)
    e.add_argument("-o", "--output", type=Path, required=True)
    e.add_argument("--format", choices=["png", "webp", "ktx2"], default="png")
    e.add_argument("--half", action="store_true", help="also write <output>_half.glb at half resolution for phones")
    i = sub.add_parser("inspect", help="check a GLB against the spec and summarise it")
    i.add_argument("file", type=Path)
    a = p.parse_args(argv)
    try:
        if a.cmd == "views":
            out = {"views": views(a.grid, a.layout, a.radius, a.center)}
        elif a.cmd == "encode":
            cfg = json.loads(a.config.read_text())
            pz = np.load(a.passes)
            n, _, s = pz["alpha"].shape[:3]
            premul, name = cfg.pop("premultiplied", False), cfg.pop("name", "impostor")
            if cfg.setdefault("grid", n) != n:
                raise ValueError(f"config grid {cfg['grid']} does not match passes grid {n}")
            b = Baker(cell=s, **cfg)
            for j in range(n):
                for i_ in range(n):
                    b.add_view(i_, j, pz["color"][j, i_], pz["alpha"][j, i_], pz["normal"][j, i_],
                               pz["distance"][j, i_], premultiplied=premul)
            files = {a.output.with_name(a.output.stem + k + a.output.suffix): v for k, v in b.glbs(a.format, name, a.half).items()}
            for path, data in files.items():
                path.write_bytes(data)
            out = {"output": str(a.output), "bytes": len(files[a.output])} | inspect(files[a.output])
            out["files"] = {str(p): len(d) for p, d in files.items()}
        else:
            out = inspect(a.file.read_bytes())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as err:
        print(json.dumps({"ok": False, "errors": [f"{type(err).__name__}: {err}"]}))
        return 1
    print(json.dumps(out, indent=1))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
