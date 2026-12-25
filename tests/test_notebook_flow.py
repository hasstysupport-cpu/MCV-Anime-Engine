"""Exercise the notebook control flow without claiming GPU inference."""
import json, sys, tempfile, unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch, MagicMock
from film_pipeline import quarantine

class NotebookFlow(unittest.TestCase):
    def setUp(self):
        self.cells={c["id"]:"".join(c["source"]) for c in json.loads(Path("Film.ipynb").read_text())["cells"]}
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.state={}
        exec(self.cells["settings"].replace("/content/",self.folder.name+"/"),self.state)
        self.calls=[]; self.downloads=[]
        self.state["run_live"]=self.fake_run
        display=ModuleType("IPython.display");display.display=lambda *a:None;display.Video=lambda *a,**k:None
        google=ModuleType("google");colab=ModuleType("google.colab");colab.files=SimpleNamespace(download=self.downloads.append)
        torch=ModuleType("torch")
        torch.cuda=SimpleNamespace(is_available=lambda:True,get_device_properties=lambda _:SimpleNamespace(name="Test T4",total_memory=15*2**30))
        self.modules=patch.dict(sys.modules,{"IPython.display":display,"google":google,"google.colab":colab,"torch":torch})
        self.modules.start();self.addCleanup(self.modules.stop)
        self.proc=patch("subprocess.check_output",side_effect=self.fake_check)
        self.proc.start();self.addCleanup(self.proc.stop)
        self.which=patch("shutil.which",return_value="/mock/tool");self.which.start();self.addCleanup(self.which.stop)

    def fake_check(self,args,**kwargs):
        if args[0]=="fc-match":return "Noto Sans Arabic"
        if "get-url" in args:return "https://github.com/hasstysupport-cpu/MCV-Anime-Engine.git"
        raise AssertionError(args)
    def fake_run(self,args,title,**kwargs):
        self.calls.append(tuple(str(x) for x in args))
        if args[0]=="git" and args[1]=="clone":self.state["REPO"].mkdir(exist_ok=True)
        if any(str(x).endswith("film_runtime.py") for x in args):
            p=self.state["ENV"]/"bin/python";p.parent.mkdir(parents=True,exist_ok=True);p.touch()
        if "episode" in args:
            p=self.state["WORK"]/"progress_dialogue/MCV_Khof_EP01_22m58s_DIALOGUE_DRAFT.mp4"
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b"x"*2048)
    def cell(self,id):exec(self.cells[id],self.state)
    def test_normal_order(self):
        for c in ("preflight","audio","setup","render","download"):self.cell(c)
        self.assertTrue(self.state["OUTPUT_READY"])
        self.assertEqual(len(self.downloads),1)
        commands=[" ".join(x) for x in self.calls]
        self.assertLess(next(i for i,v in enumerate(commands) if "film_pack.py" in v),
                        next(i for i,v in enumerate(commands) if "film_runtime.py" in v))
    def test_failed_assets_block_downstream(self):
        self.cell("preflight")
        def fail(args,title,**kwargs):
            if any(str(x).endswith("film_pack.py") for x in args):raise RuntimeError("503")
            self.fake_run(args,title,**kwargs)
        self.state["run_live"]=fail
        with self.assertRaises(RuntimeError):self.cell("audio")
        self.assertFalse(self.state["ASSETS_READY"])
        with self.assertRaises(RuntimeError):self.cell("setup")
        with self.assertRaises(RuntimeError):self.cell("render")
        self.cell("download")
        self.assertEqual(self.downloads,[])
        # Rerunning the failed cell synchronizes the existing checkout first.
        self.state["run_live"]=self.fake_run
        self.cell("audio");self.assertTrue(self.state["ASSETS_READY"])
        self.assertTrue(any("pull" in c for c in self.calls))
    def test_partial_checkpoint_preserved(self):
        p=Path(self.folder.name)/"half.png";p.write_bytes(b"partial")
        quarantine(Path(self.folder.name),p)
        self.assertFalse(p.exists())
        self.assertEqual(next((Path(self.folder.name)/"recovery").rglob("half.png")).read_bytes(),b"partial")

if __name__=="__main__":unittest.main()
