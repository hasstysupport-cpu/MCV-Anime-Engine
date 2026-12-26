import unittest,tempfile,json,zipfile
from unittest.mock import patch
from pathlib import Path
from PIL import Image,ImageDraw
import studio_next as s
import shutil

def sample(path,size):
    im=Image.new("RGB",size,"#eadfc9");d=ImageDraw.Draw(im);d.rectangle((2,2,size[0]//2,size[1]//2),fill="#31435a");im.save(path)
def fake_launch(cmd,work):
    dest=Path(cmd[cmd.index("-o")+1]);w=int(cmd[cmd.index("-W")+1]);h=int(cmd[cmd.index("-H")+1])
    if "--video-frames" in cmd:
        for n in range(int(cmd[cmd.index("--video-frames")+1])): sample(Path(str(dest)%n),(w,h))
    else:sample(dest,(w,h))
    return {"seconds":0.1,"fake":True}

class NextTests(unittest.TestCase):
    def test_flags_and_quant(self):
        a=s.motion_args("sd-cli",Path("/tmp"),"wan4","test","input.png","frame_%05d.png",frames=49)
        b=s.motion_args("sd-cli",Path("/tmp"),"wan5","test","input.png","frame_%05d.png",frames=49)
        self.assertEqual([i for i,(x,y) in enumerate(zip(a,b)) if x!=y],[4])
        self.assertEqual(a[a.index("--seed")+1],"42")
        self.assertIn("te=disk",a[a.index("--params-backend")+1])
    def test_render_cache_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp);ref=s.reference(work,"HERO");ref.parent.mkdir(parents=True);sample(ref,(640,896))
            with patch.object(s,"launch",side_effect=fake_launch) as gen:
                z=s.design(work,"sd-cli",["HERO"]);self.assertEqual(gen.call_count,14)
                with zipfile.ZipFile(z) as f:
                    self.assertIsNone(f.testzip());self.assertEqual(len(f.namelist()),30);self.assertEqual(json.loads(f.read("manifest.json"))["approval"],"UNREVIEWED")
                s.design(work,"sd-cli",["HERO"]);self.assertEqual(gen.call_count,14)
                # Tampering invalidates the checksum and triggers only required work.
                p=s.panel_path(work,"HERO","side");p.write_bytes(b"bad")
                s.design(work,"sd-cli",["HERO"]);self.assertEqual(gen.call_count,15)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg missing")
    def test_motion_encoding_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp);shot=work/"shot.png";sample(shot,(896,512))
            with patch.object(s,"launch",side_effect=fake_launch) as gen:
                report=s.compare(work,"sd-cli",shot,frames=9)
                self.assertEqual(gen.call_count,2);self.assertEqual(report["wan4"]["video"]["frames"],9)
                s.compare(work,"sd-cli",shot,frames=9);self.assertEqual(gen.call_count,2)
    def test_invalid_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):s.compare(Path(tmp),"sd-cli","missing",frames=10)

if __name__=="__main__":unittest.main()
