import json,tempfile,unittest,shutil,importlib.util
from unittest.mock import Mock,patch
import os,sys,signal
import cinema_openfield as of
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
class IsolatedImagesTest(unittest.TestCase):
 def test_existing_reference_signature_unchanged(self):
    with tempfile.TemporaryDirectory() as tmp:
      w=Path(tmp);src=w/"source/inputs/EP01_Assets/cast/HERO.png"
      src.parent.mkdir(parents=True);Image.new("RGB",(8,8),"red").save(src)
      d=of.outdir(w)/"elements";d.mkdir(parents=True)
      typ,name,desc,source=of.ELEMENTS["hero"]
      prompt=desc+", single person, head and shoulders, plain neutral background, "+of.STYLE
      sig=of.sign(dict(rev=of.REV,desc=prompt,seed=60211,source=of.sha(src),adapter=of.IP_REV))
      of.save_image(Image.new("RGB",(832,832),"blue"),d/"hero.png",sig,{})
      self.assertTrue(of.element_ready(w,"hero"))
      with patch.object(of.subprocess,"run") as launch:
       of.run_image_worker(w,"element:hero",lambda:of.element_ready(w,"hero"))
       launch.assert_not_called()
 @unittest.skipUnless(shutil.which("node"),"Node needed for actual upstream registry")
 def test_full_supervisor_and_resume(self):
    with tempfile.TemporaryDirectory() as tmp:
      w=Path(tmp);(w/"audio").mkdir()
      (w/"audio/timeline.json").write_text(json.dumps({"scenes":[{"id":"S01","start_frame":0,"end_frame":2215}]}))
      for _,(_,_,_,source) in of.ELEMENTS.items():
       p=w/"source/inputs/EP01_Assets"/(source or "places/S03_Family_TV_Room.png")
       p.parent.mkdir(parents=True,exist_ok=True);Image.new("RGB",(8,8),"red").save(p)
      generated=[]
      def simulate(work,item,ready):
       if ready():return
       kind,key=item.split(":");generated.append(item)
       if kind=="element":
        _,prompt,_,sig,size=of.element_spec(work,key)
        p=of.outdir(work)/"elements"/(key+".png")
        of.save_image(Image.new("RGB",size,"blue"),p,sig,dict(prompt=prompt))
       else:
        x=next(x for x in json.loads((of.outdir(work)/"shot_manifest.json").read_text())["shots"] if x["id"]==key)
        p=of.outdir(work)/"boards"/(key+".png")
        prompt="fixture";sig=of.sign(dict(shot=x,prompt=prompt,adapter=of.IP_REV))
        of.save_image(Image.new("RGB",(of.W,of.H),"green"),p,sig,dict(shot=x,prompt=prompt))
       self.assertTrue(ready())
      with patch.object(of,"run_image_worker",side_effect=simulate):
       of.make_boards(w)
       self.assertEqual(len(generated),22)
       self.assertTrue((of.outdir(w)/"OpenField_board_review.jpg").is_file())
       self.assertEqual(len(of.checked_shots(w)),15)
       of.make_boards(w)
       self.assertEqual(len(generated),22)
 def test_real_child_sigkill_only_retries_incomplete_image(self):
    with tempfile.TemporaryDirectory() as tmp:
      w=Path(tmp);script=w/"fake_worker.py"
      script.write_text("""import argparse,os,signal,pathlib
p=argparse.ArgumentParser()
for key in ('work','phase','item'):p.add_argument('--'+key)
a=p.parse_args();w=pathlib.Path(a.work);marker=w/'first_pid'
if not marker.exists():
 marker.write_text(str(os.getpid()))
 os.kill(os.getpid(), signal.SIGKILL)
assert not pathlib.Path('/proc',marker.read_text()).exists()
(w/'complete').write_text(str(os.getpid()))
""")
      with patch.object(of,"__file__",str(script)),patch.object(of.time,"sleep"):
       of.run_image_worker(w,"element:ammar",lambda:(w/"complete").exists())
      self.assertNotEqual((w/"first_pid").read_text(),(w/"complete").read_text())
      self.assertFalse(Path("/proc", (w/"complete").read_text()).exists())
 def test_worker_success_without_checkpoint_is_error(self):
    with tempfile.TemporaryDirectory() as tmp:
      w=Path(tmp);script=w/"empty.py";script.write_text("pass")
      with patch.object(of,"__file__",str(script)):
       with self.assertRaisesRegex(RuntimeError,"without verified checkpoint"):
        of.run_image_worker(w,"element:hero",lambda:False)
 def test_double_kill_stops_without_false_success(self):
    with patch.object(of.subprocess,"run",return_value=of.subprocess.CompletedProcess([], -9)) as launch,patch.object(of.time,"sleep"):
      with self.assertRaisesRegex(RuntimeError,"SIGKILL twice"):
       of.run_image_worker(Path("/tmp"),"element:hero",lambda:False)
      self.assertEqual(launch.call_count,2)
if __name__=="__main__":unittest.main()
