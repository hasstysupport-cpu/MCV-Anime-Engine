import json,tempfile,unittest,shutil
from pathlib import Path
from PIL import Image
from cinema_openfield import plan,manifest,outdir,ELEMENTS,sha,region_mask
class OpenFieldTest(unittest.TestCase):
 @unittest.skipUnless(shutil.which("node"),"Node needed for actual upstream registry")
 def test_registry_lock_and_resolution(self):
    with tempfile.TemporaryDirectory() as tmp:
      w=Path(tmp);(w/"audio").mkdir()
      (w/"audio/timeline.json").write_text(json.dumps({"scenes":[{"id":"S01","start_frame":0,"end_frame":2215}]}))
      d=outdir(w)/"elements";d.mkdir(parents=True)
      for i,h in enumerate(ELEMENTS):Image.new("RGB",(4,4),(i*20,0,0)).save(d/(h+".png"))
      rows=plan(w)
      shots=manifest(w,rows)
      self.assertEqual(len(shots),15);self.assertEqual(sum(x["frames"] for x in shots),2215)
      self.assertEqual([x["handle"] for x in shots[0]["refs"]],["hero","ammar","threshold"])
      self.assertTrue(all(x["sha256"]==sha(x["src"]) for s in shots for x in s["refs"]))
      self.assertEqual(shots,manifest(w,rows))
      Image.new("RGB",(4,4),"blue").save(d/"hero.png")
      with self.assertRaises(Exception):manifest(w,rows)
 def test_masks(self):
    l=region_mask("left");r=region_mask("right")
    self.assertEqual(l.getpixel((1,1)),255);self.assertEqual(r.getpixel((1,1)),0)
    self.assertEqual(r.getpixel((1100,1)),255);self.assertEqual(l.getpixel((1100,1)),0)
if __name__=="__main__":unittest.main()
