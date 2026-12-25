import json,tempfile,unittest,shutil,importlib.util
from unittest.mock import Mock
from pathlib import Path
from PIL import Image
from cinema_openfield import plan,manifest,outdir,ELEMENTS,sha,region_mask,adapter_inputs,check_adapter_attention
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
 def test_single_reference_uses_scalar(self):
    pipe=Mock();processor=Mock()
    refs=[object()]
    for width,height in [(832,832),(1152,640)]:
      k=adapter_inputs(pipe,processor,width,height,refs,["all"],[.63])
      pipe.set_ip_adapter_scale.assert_called_with(.63)
      self.assertEqual(k,{"ip_adapter_image":[refs]})
    processor.preprocess.assert_not_called()
 def test_multi_reference_uses_matching_masks(self):
    pipe=Mock();processor=Mock();refs=[object(),object(),object()]
    k=adapter_inputs(pipe,processor,1152,640,refs,["left","right","all"],[.68,.68,.4])
    pipe.set_ip_adapter_scale.assert_called_once_with([[.68,.68,.4]])
    self.assertEqual(len(processor.preprocess.call_args.args[0]),3)
    processor.preprocess.return_value.reshape.assert_called_once_with(1,3,640,1152)
    self.assertEqual(k["ip_adapter_image"],[refs])
    self.assertIn("ip_adapter_masks",k["cross_attention_kwargs"])
 def test_mismatched_refs_fail_before_inference(self):
    with self.assertRaises(ValueError):adapter_inputs(Mock(),Mock(),832,832,[object()],["all"],[])
 @unittest.skipUnless(importlib.util.find_spec("torch") and importlib.util.find_spec("diffusers"),"requires actual CPU torch and diffusers")
 def test_actual_attention(self):
    check_adapter_attention()
if __name__=="__main__":unittest.main()
