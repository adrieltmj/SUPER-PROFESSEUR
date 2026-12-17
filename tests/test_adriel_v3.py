import json
import tempfile
import unittest
from pathlib import Path
from tools.adriel_v3 import build, digest, replicate, snapshot, verify


class Fixture:
    def save_pretrained(self, out, **kwargs):
        (out/'adapter_config.json').write_text('{}')
        (out/'adapter_model.safetensors').write_bytes(b'test only')


class Preparation(unittest.TestCase):
    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/'a',Path(tmp)/'b'
            self.assertEqual(build(a),build(b))
            rows = [json.loads(line) for line in (a/'candidate.jsonl').read_text(encoding='utf8').splitlines()]
            self.assertEqual(len({r['id'] for r in rows}),246)
            self.assertTrue(all([m['role'] for m in r['messages']]==['system','user','assistant'] for r in rows))
            with self.assertRaises(FileExistsError):
                build(a)

    def test_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/'a',Path(tmp)/'b'
            pin = snapshot(Fixture(),a,dict(step=4))
            with self.assertRaises(ValueError):
                replicate(a,b,pin)
            replicate(a,b,pin,simulation=True)
            with self.assertRaises(FileExistsError):
                replicate(a,b,pin,simulation=True)
            self.assertEqual(verify(b,pin),{'step':4})
            with self.assertRaises(ValueError):
                verify(b,'0'*64)
            (b/'run.json').write_text('{}')
            with self.assertRaises(ValueError):
                verify(b,pin)
            self.assertEqual(verify(a,pin),{'step':4})

    @unittest.skipUnless(Path('/dev/shm').is_dir(),'Second filesystem unavailable')
    def test_separate_filesystems(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir='/dev/shm') as ram:
            a,b = Path(tmp)/'a',Path(ram)/'b'
            if a.parent.stat().st_dev==b.parent.stat().st_dev:
                self.skipTest('No second filesystem')
            pin = snapshot(Fixture(),a,dict(step=1))
            replicate(a,b,pin)
            self.assertEqual(digest(b/'sha256.json'),pin)
            self.assertEqual(verify(b,pin),{'step':1})
