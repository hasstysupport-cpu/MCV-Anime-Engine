import hashlib,json,subprocess,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import board_pack as bp

class BoardPackTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.scenes=[{"id":"S01","frames":24,"shots":[{"id":"one"}]}]
        self.files={"boards/one.png":self.root/"src/one.png","boards/one.json":self.root/"src/one.json"}
        self.files["boards/one.png"].parent.mkdir()
        Image.new("RGB",(64,64),"blue").save(self.files["boards/one.png"])
        self.files["boards/one.json"].write_text(json.dumps({"sha256":bp.sha(self.files["boards/one.png"])}))
        self.dest=self.root/"pack.zip"
    def create(self):
        with patch.object(bp,"describe",return_value=(self.scenes,self.files)):
            bp.create(self.root,self.dest)
    def test_roundtrip_and_bad_bundle_preserves_destination(self):
        self.create()
        target={name:self.root/"out"/Path(name).name for name in self.files}
        (self.root/"out").mkdir()
        with patch.object(bp,"describe",return_value=(self.scenes,target)):
            bp.restore(self.root,self.dest)
            self.assertEqual(bp.sha(target["boards/one.png"]),bp.sha(self.files["boards/one.png"]))
            with zipfile.ZipFile(self.dest,"a") as z:z.writestr("../escape","bad")
            with self.assertRaises(RuntimeError):bp.restore(self.root,self.dest)
            self.assertEqual(bp.sha(target["boards/one.png"]),bp.sha(self.files["boards/one.png"]))
    def test_incomplete_pack_never_exports(self):
        self.files["boards/one.json"].unlink()
        with self.assertRaises((RuntimeError,FileNotFoundError)):self.create()
        self.assertFalse(self.dest.exists())
    def test_upload_response_and_receipt_no_guest_token(self):
        self.create()
        def fake_upload(args,**kwargs):
            response=Path(args[args.index("-o")+1])
            response.write_text(json.dumps({"status":"ok","data":{"downloadPage":"https://gofile.io/d/example","size":self.dest.stat().st_size,"md5":hashlib.md5(self.dest.read_bytes()).hexdigest(),"guestToken":"SECRET"}}))
        with patch.object(bp.subprocess,"run",side_effect=fake_upload) as run:
            self.assertEqual(bp.upload(self.dest),"https://gofile.io/d/example")
            self.assertEqual(bp.upload(self.dest),"https://gofile.io/d/example")
            run.assert_called_once()
        self.assertNotIn("SECRET",self.dest.with_suffix(".gofile.json").read_text())
    def test_split_notebooks_compile_and_use_only_requested_phase(self):
        def cells(name):return {c["id"]:"".join(c["source"]) for c in json.loads(Path(name).read_text())["cells"] if c["cell_type"]=="code"}
        a,b=cells("Boards.ipynb"),cells("Motion.ipynb")
        for key,value in [*a.items(),*b.items()]:compile(value,key,"exec")
        self.assertIn("'--mode','boards'",a["draw"])
        self.assertIn("'--stage','boards'",a["setup"])
        self.assertIn("'--phase','motion'",b["render"])
        self.assertIn("'restore'",b["import_boards"])
        self.assertNotIn("Animagine",b["render"])

if __name__=="__main__":unittest.main()
