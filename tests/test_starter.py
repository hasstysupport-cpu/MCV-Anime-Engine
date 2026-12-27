import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageChops
from studio import cli,starter,project as p
from studio.share_preview import burn,media_info
from tools import shotpack

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
class StarterTest(unittest.TestCase):
    def test_actual_original_cpu_starter(self):
        filters=subprocess.check_output(["ffmpeg","-hide_banner","-filters"],text=True,stderr=subprocess.STDOUT)
        if "subtitles" not in filters:self.skipTest("FFmpeg with libass required")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"project"
            output=starter.run(root)
            self.assertEqual(shotpack.probe(output),(60,24,1280,720))
            self.assertEqual([s["codec_type"] for s in media_info(output)["streams"]],["video","audio"])
            master=root/"exports/final.mp4"
            self.assertIn("subtitle",[s["codec_type"] for s in media_info(master)["streams"]])
            # Inspect decoded pixels while speech/captions are active; compare bottom crop.
            images=[]
            for path in [master,output]:
                target=Path(d)/(path.stem+".png")
                shotpack.ff(["-ss","0.8","-i",path,"-frames:v",1,target])
                images.append(Image.open(target).convert("RGB").crop((300,590,980,690)))
            self.assertGreater(sum(ImageChops.difference(*images).convert("L").histogram()[80:]),1000)
            restored=Path(d)/"restored"
            cli.restore(restored,root/"checkpoint.zip")
            plan=p.load(restored);pack,sha=p.verified_manifest(restored,plan)
            self.assertTrue(shotpack.approved(restored/"approved",pack["shots"][0],sha,24))
            with self.assertRaises(ValueError):starter.run(root)
            (restored/"assets/captions.srt").write_text("edited",encoding="utf-8")
            with self.assertRaises(ValueError):burn(restored,p.load(restored))

if __name__=="__main__":unittest.main()
