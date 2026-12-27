import hashlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from studio import model_store as models

class ModelStoreTest(unittest.TestCase):
    def test_model_registry_pins(self):
        for group in ("design","wan4","wan5"):
            self.assertTrue(models.GROUPS[group])
            for key in models.GROUPS[group]:
                repo,rev,path,size,sha=models.MODELS[key]
                self.assertEqual(len(rev),40);self.assertEqual(len(sha),64)
                self.assertGreater(size,0)
                self.assertTrue(path)
        self.assertEqual(models.GROUPS["design"],("flux_native","qwen","fluxvae"))

    def test_download_cache_verification(self):
        data=b"original synthetic test weights"
        digest=hashlib.sha256(data).hexdigest()
        calls=[]
        def download(**kwargs):
            calls.append(kwargs)
            file=Path(kwargs["local_dir"])/"sample.bin"
            file.write_bytes(data)
            return str(file)
        module=types.SimpleNamespace(hf_hub_download=download)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.object(models,"MODELS",{"test":("example/weights","a"*40,"sample.bin",len(data),digest)}), patch.object(models,"GROUPS",{"sample":("test",)}),patch.dict(sys.modules,{"huggingface_hub":module}), patch.object(models.shutil,"disk_usage",return_value=types.SimpleNamespace(free=20*models.GIB)):
                models.fetch_models(root,"sample")
                self.assertEqual(models.model_path(root,"test").read_bytes(),data)
                self.assertEqual(len(calls),1)
                models.fetch_models(root,"sample")
                self.assertEqual(len(calls),1)
                self.assertEqual(calls[0]["revision"],"a"*40)
                models.model_path(root,"test").write_bytes(b"x"*len(data))
                models.fetch_models(root,"sample")
                self.assertEqual(len(calls),2)
                self.assertEqual(models.sha(models.model_path(root,"test")),digest)
