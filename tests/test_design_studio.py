import json,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image
from unittest.mock import patch
import design_studio as d
class DesignStudio(unittest.TestCase):
 def setUp(self):
  self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup)
  self.w=Path(self.dir.name)
  p=d.source(self.w,"HERO");p.parent.mkdir(parents=True)
  Image.new("RGB",(80,100),"#a68065").save(p)
 def fake_panel(self,work,id,key):
  if d.ready(work,id,key):return
  prompt,ref,strength,size,seed,sig=d.spec(work,id,key)
  p=d.panel_path(work,id,key);p.parent.mkdir(parents=True,exist_ok=True)
  d.save_image(Image.new("RGB",size,"#a68065"),p,sig,dict(id=id,panel=key,prompt=prompt))
 def test_full_sheet_and_archive(self):
  with patch.object(d,"worker",side_effect=self.fake_panel) as run:
   d.render(self.w,["HERO"])
   self.assertEqual(run.call_count,14)
  p=d.root(self.w)/"sheets/HERO.png";self.assertEqual(Image.open(p).size,(1600,2390))
  out=self.w/"out.zip";d.package(self.w,["HERO"],False,out)
  with zipfile.ZipFile(out) as z:
   manifest=json.loads(z.read("manifest.json"))
   self.assertEqual(manifest["approval"],"UNREVIEWED")
   self.assertEqual(len(manifest["files"]),29)
   self.assertIsNone(z.testzip())
 def test_reference_change_invalidates_first_panel(self):
  self.fake_panel(self.w,"HERO","front")
  self.assertTrue(d.ready(self.w,"HERO","front"))
  src=self.w/"sheet.png";Image.new("RGB",(400,800),"red").save(src)
  d.import_sheet(self.w,"HERO",src,[.1,.2,.6,.8])
  self.assertFalse(d.ready(self.w,"HERO","front"))
  self.fake_panel(self.w,"HERO","front");self.assertTrue(d.ready(self.w,"HERO","front"))
 def test_missing_panels_block_pack(self):
  with self.assertRaisesRegex(RuntimeError,"Unverified panel"):
   d.package(self.w,["HERO"],False,self.w/"missing.zip")
 def test_cast_and_crop_validation(self):
  self.assertEqual(len(d.select("all")),16)
  with self.assertRaises(ValueError):d.select("../bad")
  with self.assertRaises(ValueError):d.import_sheet(self.w,"HERO","unused",[0,.3,1,.1])
 def test_notebook_compiles(self):
  n=json.loads(Path("DesignStudio.ipynb").read_text())
  for c in n["cells"]:
   if c["cell_type"]=="code":compile("".join(c["source"]),c["id"],"exec")
  self.assertIn("upload", [c["id"] for c in n["cells"]])
if __name__=="__main__":unittest.main()
