import json
import shutil
import subprocess
import tempfile
import unittest
import zipfile
import wave
from pathlib import Path
from PIL import Image
from studio import cli, project as p
from tools import shotpack

class GenericStudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"film";self.root.mkdir()
        (self.root/"inputs").mkdir()
        for name in ("cast","place","board"):
            Image.new("RGB",(160,96),(40,80,120)).save(self.root/"inputs"/(name+".png"))
        self.data={"schema_version":1,"title":"Independent test","style":"Original 2D illustration","fps":24,"image_model":"import","motion_model":"external","characters":[{"id":"A","description":"Person","reference":"inputs/cast.png"}],"locations":[{"id":"L","description":"Room","reference":"inputs/place.png"}],"shots":[{"id":"S1","frames":12,"seed":42,"characters":["A"],"location":"L","board_prompt":"A by window","motion_prompt":"A blinks","reference":"inputs/board.png"}]}
        self.write()
    def write(self):
        (self.root/"project.json").write_text(json.dumps(self.data))
    def command(self,*args):
        cli.main(["--project",str(self.root),*args])
    def ready(self):
        self.command("design");self.command("approve","design")
        self.command("boards");self.command("approve","boards")
    def test_import_review_and_manual_handoff(self):
        self.command("preflight")
        with self.assertRaises(SystemExit):
            self.command("boards")
        self.ready()
        self.command("motion")
        handoff=p.read(self.root/"motion_handoff.json")
        self.assertEqual(handoff["shots"][0]["motion_prompt"],"A blinks")
        self.assertEqual(handoff["shots"][0]["duration_seconds"],0.5)
        self.data["motion_model"]="hf-a14b";self.write()
        self.command("motion")
        self.assertEqual(p.read(self.root/"motion_handoff.json")["model"],"hf-a14b")
        Image.new("RGB",(768,432),"black").save(self.root/"boards/S1.png")
        with self.assertRaises(SystemExit):
            self.command("motion")
    def test_bad_plan(self):
        self.data["shots"][0]["frames"]=97;self.write()
        with self.assertRaises(ValueError):p.load(self.root)
        self.data["shots"][0]["frames"]=12
        self.data["shots"][0]["reference"]="../bad.png";self.write()
        with self.assertRaises(ValueError):p.load(self.root)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_full_cpu_project_and_recovery(self):
        self.ready()
        source=self.root/"input.mp4"
        shotpack.ff(["-f","lavfi","-i","testsrc2=size=160x96:rate=16:duration=0.75","-c:v","libx264",source])
        self.command("accept","S1",str(source))
        # Supplied original silent audio and a synthetic caption for verification.
        with wave.open(str(self.root/"inputs/dialogue.wav"),"wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"));w.writeframes(b"\x00"*16000)
        (self.root/"inputs/captions.srt").write_text("1\n00:00:00,000 --> 00:00:00,500\nTest\n")
        self.data["post"]={"audio":"inputs/dialogue.wav","captions":"inputs/captions.srt"};self.write()
        self.command("assemble")
        target=self.root/"exports/final.mp4"
        self.assertEqual(shotpack.probe(target),(12,24,1280,720))
        info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_type","-of","json",str(target)]))
        self.assertEqual({x["codec_type"] for x in info["streams"]},{"video","audio","subtitle"})
        from studio.dashboard import dashboard
        self.assertIn("Verified output",dashboard(self.root))
        self.assertIn("1/1 accepted clips",dashboard(self.root))
        self.command("checkpoint")
        restored=self.root.parent/"restored"
        cli.main(["--project",str(restored),"restore",str(self.root/"checkpoint.zip")])
        p.require_approval(restored,p.load(restored),"boards")
        pack,sha=shotpack.load_pack(restored)
        self.assertTrue(shotpack.approved(restored/"approved",pack["shots"][0],sha,24))
    def test_zip_security(self):
        archive=self.root/"bad.zip"
        with zipfile.ZipFile(archive,"w") as z:z.writestr("../outside.txt","x")
        with self.assertRaises(ValueError):cli.restore(self.root.parent/"other",archive)
    def test_graph_prompts_are_project_inputs(self):
        from studio import comfy_backend as b
        graph=b.wan_graph("A robot turns","board.png",33,45,"wan5","no warping",12)
        enc=[node["inputs"]["text"] for node in graph.values() if node["class_type"]=="CLIPTextEncode"]
        self.assertEqual(enc,["A robot turns","no warping"])
        sampler=next(node for node in graph.values() if node["class_type"]=="KSampler")
        self.assertEqual(sampler["inputs"]["steps"],12)
        self.assertEqual(sampler["inputs"]["seed"],45)
    def test_notebook_cells_compile(self):
        nb=json.loads(Path("Studio.ipynb").read_text())
        for c in nb["cells"]:
            if c["cell_type"]=="code":compile("".join(c["source"]),"Studio.ipynb","exec")

if __name__=="__main__":unittest.main()
