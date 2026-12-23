import unittest, math
from pathlib import Path
from collapsecad.parameters import load_profile,get_variant
from collapsecad.kinematics import evaluate_state
from collapsecad.geometry import Box,Vec3,rotation_z,translation,obb_penetration_depth
from collapsecad.errors import ParameterError,CertificationDataError
PROFILE=load_profile(Path(__file__).parents[1]/'data/development_profile.json')
class KinematicsTests(unittest.TestCase):
    def test_nominal_envelopes(self):
        expected={'20std':(6058.,2438.,2591.),'40std':(12192.,2438.,2591.),'40hc':(12192.,2438.,2896.)}
        for name,v in PROFILE.variants.items():self.assertEqual(v.envelope_mm,expected[name])
    def test_endpoints(self):
        for v in PROFILE.variants.values():
            a=evaluate_state(v,PROFILE.mechanism,0);z=evaluate_state(v,PROFILE.mechanism,1)
            self.assertAlmostEqual(a.roof_top_z_mm,v.height_mm)
            self.assertAlmostEqual(z.roof_top_z_mm,z.collapsed_height_mm)
    def test_staging(self):
        v=get_variant(PROFILE,'40std')
        early=evaluate_state(v,PROFILE.mechanism,.125)
        self.assertEqual(early.roof_top_z_mm,v.height_mm)
        self.assertTrue(0<early.end_frame_angle_deg<90)
        late=evaluate_state(v,PROFILE.mechanism,.5)
        self.assertEqual(late.end_frame_angle_deg,0)
        self.assertLess(late.roof_top_z_mm,v.height_mm)
    def test_progress_samples(self):
        for v in PROFILE.variants.values():
            last=float('inf')
            for i in range(41):
                state=evaluate_state(v,PROFILE.mechanism,i/40)
                self.assertLessEqual(state.roof_top_z_mm,last+1e-8);last=state.roof_top_z_mm
                self.assertEqual(len([c for c in state.components if c.group=='SideLeft']),v.side_leaf_count)
                for c in state.components:
                    self.assertTrue(all(math.isfinite(a) for pt in c.box.vertices() for a in (pt.x,pt.y,pt.z)))
    def test_bad_progress(self):
        for value in [-.01,1.01]:
            with self.assertRaises(ParameterError):evaluate_state(get_variant(PROFILE,'20std'),PROFILE.mechanism,value)
    def test_certification_denied(self):
        with self.assertRaises(CertificationDataError):PROFILE.require_certification_release()
    def test_rotation_and_overlap(self):
        q=rotation_z(90).apply(Vec3(1,0,0))
        self.assertAlmostEqual(q.x,0);self.assertAlmostEqual(q.y,1)
        a=Box('a',2,2,2)
        self.assertEqual(obb_penetration_depth(a,Box('b',2,2,2,translation(2,0,0))),0)
        self.assertAlmostEqual(obb_penetration_depth(a,Box('b',2,2,2,translation(1,0,0))),1)
if __name__=='__main__':unittest.main()
