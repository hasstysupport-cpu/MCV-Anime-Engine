import unittest
from quick_s01 import flux_graph, wan_graph, split, native_frames
from opening_v2 import SHOT_SPECS

class TestQuickS01(unittest.TestCase):
    def test_duration(self):
        starts=[round(x[0]*24) for x in SHOT_SPECS]+[2215]
        parts=[n for a,b in zip(starts,starts[1:]) for n in split(b-a)]
        self.assertEqual(sum(parts),2215)
        self.assertEqual(len(parts),37)
        for n in parts:
            self.assertTrue(1<=n<=72 and native_frames(n)<=49)
            self.assertEqual(native_frames(n)%4,1)
            self.assertGreaterEqual(native_frames(n)*24/16,n)
    def test_graph(self):
        for graph in (flux_graph("test",["a.png","b.png"],(768,432),1),wan_graph("test","a.png",49,1,"wan4")):
            for k,node in graph.items():
                for val in node["inputs"].values():
                    if isinstance(val,list):self.assertIn(val[0],graph);self.assertLess(int(val[0]),int(k))
            self.assertEqual(list(graph.values())[-1]["class_type"],"SaveImage")
if __name__=="__main__":unittest.main()
