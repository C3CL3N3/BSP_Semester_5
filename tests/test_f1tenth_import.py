"""CSV scaling, explicit width approximation and geometry validation."""

import json
from pathlib import Path
import tempfile
import unittest

from tools.import_f1tenth import convert


class ImportTests(unittest.TestCase):
    def test_closed_centerline_scaling_and_metadata(self):
        import math
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'circle.csv';out=Path(folder)/'circle.json'
            points=[(10*math.cos(i*math.tau/100),10*math.sin(i*math.tau/100)) for i in range(100)]
            source.write_text('# x_m, y_m, w_tr_right_m, w_tr_left_m\n'+''.join(f'{x},{y},1.1,1.1\n' for x,y in points))
            track=convert(source,out)
            self.assertAlmostEqual(track.width,22.)
            self.assertGreater(track.length,620.)
            self.assertLess(track.length,630.)
            data=json.loads(out.read_text())
            self.assertEqual(data['reference_points'][0],data['reference_points'][-1])
            self.assertEqual(data['source']['coordinate_scale'],10.)
            self.assertIsNone(data['source']['width_override_m'])
            with self.assertRaises(FileExistsError):convert(source,out)
            source.write_text(source.read_text().replace('1.1,1.1','1.0,1.2'))
            with self.assertRaises(ValueError):convert(source,Path(folder)/'bad.json')
            converted=convert(source,Path(folder)/'approx.json',width=12.)
            self.assertEqual(converted.width,12.)

    def test_rejects_racelines_and_bad_values(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'bad.csv'
            for text in ['0,0,1,2,3,4,5\n','nan,0,1,1\n','0,0,-1,1\n']:
                source.write_text(text)
                with self.assertRaises(ValueError):convert(source,Path(folder)/'bad.json')
