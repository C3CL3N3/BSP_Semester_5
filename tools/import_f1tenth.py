"""Convert a local F1TENTH centerline CSV into this project's track JSON.

Only the four-column centerline format is accepted. Occupancy images/YAML and
seven-column racelines are different inputs. Download source data separately.
"""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from track import Track


def convert(source, output, *, scale=10., width=None, name=None):
    source, output = Path(source), Path(output)
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError('Scale must be finite and positive.')
    if width is not None and (not math.isfinite(width) or width <= 0):
        raise ValueError('Width override must be finite and positive (target metres).')
    width_override = width
    raw = source.read_bytes()
    rows = []
    for values in csv.reader(line for line in raw.decode('utf-8-sig').splitlines()
                             if line.strip() and not line.lstrip().startswith('#')):
        if len(values) != 4:
            raise ValueError('Expected centerline columns x_m,y_m,w_tr_right_m,w_tr_left_m.')
        values = [float(v.strip()) for v in values]
        if not all(math.isfinite(v) for v in values) or min(values[2:]) <= 0:
            raise ValueError('Coordinates must be finite and half-widths positive.')
        rows.append(values)
    if len(rows) < 4:
        raise ValueError('Need at least four centerline points.')
    points = [[r[0]*scale, r[1]*scale] for r in rows]
    # The simulator currently buffers one symmetric constant-width reference path.
    half_widths = [v*scale for r in rows for v in r[2:]]
    if width is None:
        if not all(math.isclose(v,half_widths[0],rel_tol=1e-4,abs_tol=1e-6) for v in half_widths):
            raise ValueError('Variable/asymmetric widths are unsupported. Pass --width explicitly to approximate them.')
        width = 2*half_widths[0]
    if math.dist(points[0],points[-1]) < 1e-6:
        points[-1] = points[0].copy()
    else:
        # Reject broken/open traces whose closing link would introduce a large shortcut.
        lengths = sorted(math.dist(a,b) for a,b in zip(points,points[1:]))
        if math.dist(points[0],points[-1]) > 5*lengths[len(lengths)//2]:
            raise ValueError('Centerline has a large closure gap; inspect it before conversion.')
        points.append(points[0].copy())
    data = {'schema_version':1, 'name':name or source.stem, 'units':'m',
            'width_m':width, 'checkpoint_spacing_m':25., 'reference_points':points,
            'source':{'repository':'https://github.com/f1tenth/f1tenth_racetracks',
                      'file':source.name, 'sha256':hashlib.sha256(raw).hexdigest(),
                      'coordinate_scale':scale, 'width_override_m':width_override,
                      'license':'Upstream repository: GPL-3.0; retain upstream license and attribution when sharing derived data.'}}
    track = Track({**data,'shape':'polyline'})  # Validate closure, topology and road buffering before writing.
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as handle:
        json.dump(data,handle,indent=2,allow_nan=False);handle.write('\n')
    return track


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--scale',type=float,default=10.,help='Coordinate and input width multiplier; 10 converts 1:10 coordinates to full-size units')
    parser.add_argument('--width',type=float,help='Explicit symmetric width approximation, in target metres')
    parser.add_argument('--name')
    args=parser.parse_args()
    try:
        track=convert(args.source,args.output,scale=args.scale,width=args.width,name=args.name)
        print(f'Saved {args.output}: {track.length:.2f} m, {track.width:g} m wide. Active config unchanged.')
    except (OSError,ValueError) as exc:
        parser.exit(1,f'Import failed: {exc}\n')


if __name__=='__main__':main()
