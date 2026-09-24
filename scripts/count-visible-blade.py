"""ART-16: count sheathed-blade pixels showing outside the scabbard in part-ID renders.

Reads the `<key>_id.png` files written by `render-part-masks.py --all-sheathed` (blade = yellow).
A blade fully inside its scabbard is hidden by it, so every yellow pixel is blade poking out.

  py -3.13 scripts/count-visible-blade.py <mask dir> [<mask dir> ...]
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

for d in map(Path, sys.argv[1:]):
    counts = {}
    for f in sorted(d.glob('*_id.png')):
        a = np.asarray(Image.open(f).convert('RGBA')).astype(int)
        counts[f.name[:-7]] = int(((a[..., 0] > 200) & (a[..., 1] > 200) & (a[..., 2] < 60) & (a[..., 3] > 128)).sum())
    bad = {k: v for k, v in counts.items() if v}
    clips = {}
    for k in bad:
        clips.setdefault(k.rsplit('_d', 1)[0], set()).add(k.rsplit('_d', 1)[1][:2])
    out = dict(poses=len(counts), posesWithVisibleBlade=len(bad), totalVisibleBladePixels=sum(bad.values()),
               maxPixelsInOnePose=max(bad.values()) if bad else 0,
               clipsAndFacings={c: sorted(v) for c, v in clips.items()},
               worst=sorted(bad.items(), key=lambda kv: -kv[1])[:20])
    (d / 'blade-visibility.json').write_text(json.dumps(out, indent=1))
    print(d.name, json.dumps({k: v for k, v in out.items() if k != 'worst'}), out['worst'][:5])
