"""Helical gear inputs, geometry and hand-over record. No SolidWorks: only Helix.cs is compiled."""
import json
import math
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEAR = ROOT / 'sw/solidworks-automation/scripts/gear'
CSC = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
HARNESS = '''
using System;using System.Linq;using System.Globalization;
class Program{static int Main(string[] a){
 System.Threading.Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;
 try{var g=Helix.Parse(Helix.Fields(a));
  Console.WriteLine(String.Join(" ",new[]{g.Mid,g.Tip,g.Root,g.Twist,g.Lead,g.Volume,g.JoinR}.Select(v=>v.ToString("R"))));
  Console.WriteLine(String.Join(" ",Enumerable.Range(0,21).Select(i=>g.Half(g.Root+(g.Tip-g.Root)*i/20).ToString("R"))));
  Console.Write(g.Record());return 0;
 }catch(ArgumentException e){Console.WriteLine(e.Message);return 1;}}}
'''


def space(r, z, mn, alpha, beta, steps=4000):
    """Half angle of the tooth space at radius r: the widest cut of the rolling rack, found by search.

    Shares no formula with Helix.cs. The normal rack is only stretched by 1/cos(beta) along the pitch line."""
    a, c = math.radians(alpha), math.cos(math.radians(beta))
    R, d, rho = mn*z/2/c, .95*mn, .3*mn
    best = 0
    for i in range(steps+1):
        h = 1.25*mn - 2.5*mn*i/steps                       # depth below the pitch line
        if R-h > r:
            continue
        if h > d + rho*math.sin(a):
            y = math.pi*mn/4 - d*math.tan(a) - rho/math.cos(a) + math.sqrt(max(0, rho**2-(h-d)**2))
        else:
            y = math.pi*mn/4 - h*math.tan(a)
        s = math.sqrt(max(0, r*r-(R-h)**2))
        for side in (s, -s):
            best = max(best, (y/c-side)/R + math.atan2(side, R-h))
    return best


@unittest.skipUnless(CSC.is_file(), 'needs the .NET Framework C# compiler')
class HelicalGear(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        main = Path(cls.tmp.name) / 'Main.cs'
        main.write_text(HARNESS, 'utf8')
        cls.exe = main.with_suffix('.exe')
        done = subprocess.run([str(CSC), '/nologo', '/out:'+str(cls.exe), str(main), str(GEAR/'src/Helix.cs')], capture_output=True)
        if done.returncode:
            raise AssertionError(done.stdout.decode('utf8', 'replace'))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def call(self, **change):
        given = dict(teeth=24, module_mm=3, pressure_deg=20, helix_deg=15, hand='left', width_mm=24, bore_mm=24)
        given.update(change)
        done = subprocess.run([str(self.exe), *(f'{k}={v}' for k, v in given.items() if v is not None)], capture_output=True, text=True)
        return done.returncode, done.stdout

    def values(self, **change):
        code, text = self.call(**change)
        self.assertEqual(code, 0, text)
        first, second, record = text.split('\n', 2)
        return [float(v) for v in first.split()], [float(v) for v in second.split()], json.loads(record)

    def test_normal_inputs_and_pitch_cylinder_helix(self):
        for hand, sign in (('left', -1), ('right', 1)):
            (mid, tip, root, twist, lead, *_), _, _ = self.values(hand=hand)
            d = 3/math.cos(math.radians(15))*24
            self.assertAlmostEqual(2*mid, d, 9)
            self.assertAlmostEqual(2*tip, d+6, 9)
            self.assertAlmostEqual(2*root, d-7.5, 9)
            self.assertAlmostEqual(lead, math.pi*d/math.tan(math.radians(15)), 7)
            self.assertAlmostEqual(math.degrees(twist), sign*360*24/lead, 9)

    def test_profile_and_volume_match_a_rolling_rack(self):
        for z, beta in ((24, 15), (36, 15), (24, 0), (20, 30)):
            with self.subTest(z=z, beta=beta):
                (mid, tip, root, _, _, volume, _), half, _ = self.values(teeth=z, helix_deg=beta)
                for i, got in enumerate(half[1:], 1):
                    r = root+(tip-root)*i/20
                    self.assertLess(abs(got-space(r, z, 3, 20, beta))*r, .0005)
                n, area = 300, math.pi*(tip**2-12**2)
                f = [2*space(root+(tip-root)*(i+.5)/n, z, 3, 20, beta, 1500)*(root+(tip-root)*(i+.5)/n) for i in range(n)]
                area -= z*sum(f)*(tip-root)/n
                self.assertLess(abs(area*24/volume-1), 1e-4)

    def test_record_form(self):
        _, _, record = self.values()
        self.assertEqual(record, json.loads('{"schema":"cad-skills-ops/1","units":"mm","calls":[{"op":"Start","args":[]},'
            '{"op":"Gear","args":[{"teeth":24,"module_mm":3,"pressure_deg":20,"helix_deg":15,"hand":"left","width_mm":24}]},'
            '{"op":"Round","args":["Passage","Bore",24,null,10,0,0,null,null]}]}'))

    def test_refused_inputs(self):
        for text, change in [('undercut', dict(teeth=14)), ('helix angle', dict(helix_deg=3)), ('helix angle', dict(helix_deg=31)),
                ('helix angle', dict(helix_deg=-15)), ('bore larger', dict(bore_mm=62)), ('positive', dict(width_mm=0)),
                ('finite', dict(module_mm='NaN')), ('whole number', dict(teeth=24.5)), ('hand must', dict(hand='up')),
                ('over the width', dict(width_mm=300)), ('missing input', dict(hand=None)), ('unknown input', dict(modul=3)),
                ('pressure angle', dict(pressure_deg=30))]:
            with self.subTest(text=text, change=change):
                code, out = self.call(**change)
                self.assertEqual(code, 1, out)
                self.assertTrue(out.startswith('Refused: ') and text in out, out)

    def test_every_source_is_packaged(self):
        files = (ROOT/'setup183/files.txt').read_text('utf8').splitlines()
        for path in [*(GEAR/'src').glob('*.cs'), GEAR/'斜齿轮.md']:
            self.assertIn(path.relative_to(ROOT).as_posix(), files)


if __name__ == '__main__':
    unittest.main()
