"""Synthetic prismatic plate. No user models, SolidWorks or online input needed."""
from pathlib import Path
import sys,unittest
from shapely.geometry import LineString,Point
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sw/v158'))
from sw_layout158 import choose


def plate():
    centers=[[x,y] for x in [-100,-40,40,100] for y in [-80,0,80]]
    corners=[[-120,-94],[120,-94],[120,94],[-120,94]]
    return dict(profile='CN-M',extent=[240,188,10],scale=.25,
                holes=[dict(center=p,diameter=4 if i<6 else 9) for i,p in enumerate(centers)],
                outline=[dict(kind='line',start=a,end=b) for a,b in zip(corners,corners[1:]+corners[:1])],openings=[])


class DetailLayout(unittest.TestCase):
    def test_room_for_index(self):
        j=plate()
        level,d,leaders=choose(j)
        self.assertGreater(d['scale'],j['scale'])
        self.assertGreater((abs(d['center'][1]-level)-d['radius'])*j['scale'],4.9)
        self.assertAlmostEqual(d['scale']*d['radius'],33)
        self.assertNotIn(d['anchor'],(0,6))
        self.assertEqual(choose(j),(level,d,leaders))

    def test_avoid_leader_and_index(self):
        for profile in ['CN-M','US-M']:
            j=plate()
            j['profile']=profile
            level,d,leaders=choose(j)
            self.assertEqual(len(leaders),2)
            paths=[]
            for id,xy in zip([0,6],leaders):
                a=[v*j['scale'] for v in j['holes'][id]['center']]
                b=list(xy)
                if profile=='US-M':
                    b[0]+=17 if a[0]>=xy[0] else -17
                paths.append(LineString([a,b,xy]))
            self.assertGreater(paths[0].distance(paths[1]),1)
            for line in paths:
                ctr=Point([x*j['scale'] for x in d['center']])
                self.assertGreater(line.distance(ctr),j['scale']*d['radius']+1)

    def test_unresolved(self):
        j=plate()
        j['holes']=j['holes'][:1]
        with self.assertRaisesRegex(ValueError,'2\\+ bores'):choose(j)
        j=plate()
        for h in j['holes']:h['center'][1]=0.
        with self.assertRaisesRegex(ValueError,'no safe index'):choose(j)
