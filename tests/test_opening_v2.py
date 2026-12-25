import json,tempfile,unittest
from pathlib import Path
from opening_v2 import scene_plan,portrait_canvas,valid_board,sign,W,H
from PIL import Image
class OpeningV2(unittest.TestCase):
 def test_scene_plan(self):
    with tempfile.TemporaryDirectory() as t:
      path=Path(t)/"audio";path.mkdir()
      (path/"timeline.json").write_text(json.dumps({"scenes":[{"id":"S01","start_frame":0,"end_frame":2215}]}))
      p=scene_plan(Path(t))
      self.assertEqual(len(p),15);self.assertEqual(sum(x["frames"] for x in p),2215)
      self.assertEqual([x["role"] for x in p[:9]],["door","AMMAR","HERO","AMMAR","HERO","AMMAR","HERO","AMMAR","HERO"])
      for x in p:self.assertLessEqual(x["render_frames"],241);self.assertEqual(x["render_frames"]%8,1)
      for a,b in zip(p,p[1:]):self.assertEqual(a["end_frame"],b["start_frame"])
 def test_portrait_canvas(self):
    with tempfile.TemporaryDirectory() as t:
      p=Path(t)/"portrait.png";Image.new("RGB",(832,1216),"red").save(p)
      im=portrait_canvas(p);self.assertEqual(im.size,(W,H));self.assertEqual(im.getpixel((W//2,H//2)),(255,0,0))
 def test_cache_signature(self):
    self.assertNotEqual(sign({"prompt":"old"}),sign({"prompt":"new"}))
if __name__=="__main__":unittest.main()
