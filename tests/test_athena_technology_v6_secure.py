"""Opt-in protected backend tests, with only synthetic local learner data."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import os
import shutil
import sqlite3
import stat
import tempfile
import threading
import unittest

try:
    import cryptography
except ImportError:
    raise unittest.SkipTest('optional requirements-athena-protected.txt not installed')

if os.name!='posix':
    raise unittest.SkipTest('protected backend currently requires POSIX')

from tools import athena_technology_protected as protected
from tools.athena_technology_progress import TechnologyProgressStore
from tools import athena_technology_teaching as teach

KEY=b'K'*32
OTHER=b'X'*32
PROFILE='local_audit'

ANSWERS = {
    'computing':('160','17','15','Ajouter un test ciblé','11','Utiliser les mêmes entrées'),
    'ai':('Classification de textes','4/5','4/5','3/4','1024','Un lot final distinct'),
    'robotics':('60','30','10','-15','Passer à un état de repli et réévaluer','Répéter les mêmes perturbations et conserver les échecs'),
    'electronics':('Il est nul','4','9','256','60','20'),
    'telecommunications':('60','6','50','4/5','4','Contrôler la charge et répéter les mesures'),
    'cybersecurity':('La propagation liée à la réutilisation du secret','Écriture','Refus de lecture','7/10','Aucun droit','S’arrêter et obtenir une autorisation explicite avant extension'),
}


def act(store,state,action,response=None,unit=None):
    return store.act(state['profile'],state['session_id'],state['revision'],action,
                     state['question']['id'],response,unit,checkpoint=state['checkpoint'])


class SecureProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.directory=self.root/'secure'
        self.dbfile=self.directory/protected.FILENAME
        self.now=100000
        self.store=self.reopen()

    def reopen(self,key=KEY):
        return protected.ProtectedTechnologyProgressStore(self.directory,key,clock=lambda:self.now)

    def start(self):
        return self.store.start(PROFILE,'computing',seed=2)

    def resume(self,state,store=None):
        return (store or self.reopen()).resume(PROFILE,state['session_id'],checkpoint=state['checkpoint'])

    def test_full_six_discipline_paths(self):
        for discipline,answers in ANSWERS.items():
            with self.subTest(discipline=discipline):
                seed=2
                v=self.store.start(PROFILE,discipline,seed=seed)
                for i,expected in enumerate(answers):
                    current=teach.exercise(v['target'],seed+i)
                    sample=current['options'][0] if current['options'] else '0'
                    ref=teach.grade(v['target'],seed+i,current['id'],sample,current['unit'])['answer']
                    self.now+=1
                    v=act(self.reopen(),v,'attempt',ref,current['unit'])
                    self.assertEqual(self.resume(v),{k:x for k,x in v.items() if k!='feedback'})
                    self.now+=1
                    v=act(self.reopen(),v,'attempt',expected,v['question']['unit'])
                    self.assertEqual(self.resume(v),{k:x for k,x in v.items() if k!='feedback'})
                    self.assertEqual(v['checkpoint']['revision'],(i+1)*2)
                self.assertEqual(v['phase'],'complete')
                self.assertEqual(v['levels_with_progression_evidence'],6)
                self.assertFalse(v['mastery_certified'])

    def test_permissions_and_existing_directory_refusal(self):
        self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode),0o700)
        self.assertEqual(stat.S_IMODE(self.dbfile.stat().st_mode),0o600)
        s=self.start()
        self.dbfile.chmod(0o644)
        with self.assertRaises(ValueError):
            self.resume(s)
        self.assertEqual(stat.S_IMODE(self.dbfile.stat().st_mode),0o644)
        self.dbfile.chmod(0o600)
        self.directory.chmod(0o755)
        with self.assertRaises(ValueError):
            self.reopen()
        self.directory.chmod(0o700)
        self.assertEqual(self.resume(s)['revision'],0)
        open_dir=self.root/'public'
        open_dir.mkdir();open_dir.chmod(0o755)
        with self.assertRaises(ValueError):
            protected.ProtectedTechnologyProgressStore(open_dir,KEY)
        self.assertFalse((open_dir/protected.FILENAME).exists())

    def test_symlink_and_hardlink_refusal(self):
        s=self.start()
        alias=self.root/'alias'
        alias.symlink_to(self.directory,target_is_directory=True)
        with self.assertRaises(ValueError):
            protected.ProtectedTechnologyProgressStore(alias,KEY)
        link=self.root/'hardlink'
        os.link(self.dbfile,link)
        with self.assertRaises(ValueError):
            self.resume(s)
        link.unlink()
        original=self.root/'moved'
        self.dbfile.rename(original)
        self.dbfile.symlink_to(original)
        with self.assertRaises(ValueError):
            self.reopen()
        self.dbfile.unlink()
        original.rename(self.dbfile)
        self.assertEqual(self.resume(s)['revision'],0)

    def test_ciphertext_and_wrong_key(self):
        v=self.start()
        marker='123456789012345678'
        with closing(sqlite3.connect(self.dbfile)) as db:
            first=db.execute(f'SELECT payload FROM {protected.TABLE} WHERE id=?',(v['session_id'],)).fetchone()[0]
        v=act(self.store,v,'attempt',marker,'bits')
        with closing(sqlite3.connect(self.dbfile)) as db:
            second=db.execute(f'SELECT payload FROM {protected.TABLE} WHERE id=?',(v['session_id'],)).fetchone()[0]
        self.assertNotEqual(first[:12],second[:12])
        self.assertNotIn(marker.encode(),second)
        self.assertNotIn(marker.encode(),self.dbfile.read_bytes())
        self.assertNotIn(b'"events"',second)
        before=self.dbfile.read_bytes()
        with self.assertRaises(ValueError):
            self.reopen(OTHER)
        self.assertEqual(self.dbfile.read_bytes(),before)
        self.assertEqual(self.resume(v)['attempts'],1)

    def test_cipher_and_scope_tampering(self):
        for field in ('ciphertext','nonce','profile','id','updated_at'):
            with self.subTest(field=field):
                v=self.start()
                ident=v['session_id']
                checkpoint=v['checkpoint']
                with closing(sqlite3.connect(self.dbfile)) as db,db:
                    if field in ('ciphertext','nonce'):
                        enc=db.execute(f'SELECT payload FROM {protected.TABLE} WHERE id=?',(ident,)).fetchone()[0]
                        offset=0 if field=='nonce' else len(enc)-1
                        changed=enc[:offset]+bytes([enc[offset]^1])+enc[offset+1:]
                        db.execute(f'UPDATE {protected.TABLE} SET payload=? WHERE id=?',(changed,ident))
                    else:
                        value={'profile':'other_profile','id':'f'*32,'updated_at':self.now+1}[field]
                        db.execute(f'UPDATE {protected.TABLE} SET {field}=? WHERE id=?',(value,ident))
                with self.assertRaises(ValueError):
                    self.reopen().resume('other_profile' if field=='profile' else PROFILE,
                                         'f'*32 if field=='id' else ident,checkpoint=checkpoint)

    def test_checkpoint_required_and_stale(self):
        v=self.start()
        for changed in (None,{},dict(v['checkpoint'],revision=1),dict(v['checkpoint'],auth='0'*64),
                        dict(v['checkpoint'],record_tag='0'*64)):
            with self.subTest(checkpoint=changed):
                with self.assertRaises(ValueError):
                    self.reopen().resume(PROFILE,v['session_id'],checkpoint=changed)
        advanced=act(self.store,v,'attempt','16','bits')
        with self.assertRaises(ValueError):
            self.resume(v)
        with self.assertRaises(ValueError):
            act(self.store,v,'skip')
        self.assertEqual(self.resume(advanced)['revision'],1)
        with self.assertRaises(ValueError):
            self.store.resume('different',advanced['session_id'],checkpoint=advanced['checkpoint'])

    def test_rollback_and_missing_row_detected_with_latest_checkpoint(self):
        v=self.start()
        older=self.root/'older.db'
        shutil.copyfile(self.dbfile,older)
        latest=act(self.store,v,'attempt','16','bits')
        current=self.root/'current.db'
        shutil.copyfile(self.dbfile,current)
        shutil.copyfile(older,self.dbfile)
        with self.assertRaises(ValueError):
            self.resume(latest)
        # Explicit known limitation: restoring both authentic versions passes.
        self.assertEqual(self.resume(v)['revision'],0)
        shutil.copyfile(current,self.dbfile)
        with closing(sqlite3.connect(self.dbfile)) as db,db:
            db.execute(f'DELETE FROM {protected.TABLE} WHERE id=?',(latest['session_id'],))
        with self.assertRaises(ValueError):
            self.resume(latest)

    def test_checkpointed_listing(self):
        one=self.start()
        two=self.store.start(PROFILE,'ai')
        other=self.store.start('other','robotics')
        report=self.store.list_sessions(PROFILE,checkpoints=[one['checkpoint'],two['checkpoint']])
        self.assertEqual({s['session_id'] for s in report['sessions']},{one['session_id'],two['session_id']})
        self.assertFalse(report['database_completeness_verified'])
        for checkpoints in ([one['checkpoint'],one['checkpoint']],[other['checkpoint']],[{}],[None],
                            [one['checkpoint']]*51):
            with self.subTest(size=len(checkpoints)):
                with self.assertRaises(ValueError):
                    self.store.list_sessions(PROFILE,checkpoints=checkpoints)

    def test_concurrent_actions_and_invalid_action(self):
        v=self.start()
        with self.assertRaises(ValueError):
            act(self.store,v,'attempt','1/0','bits')
        self.assertEqual(self.resume(v)['revision'],0)
        gate=threading.Barrier(2)
        def write():
            s=self.reopen()
            gate.wait(timeout=4)
            try:
                return act(s,v,'hint')
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=[pool.submit(write) for _ in range(2)]
            outcomes=[item.result(timeout=10) for item in results]
        valid=[s for s in outcomes if s is not None]
        self.assertEqual(len(valid),1)
        self.assertEqual(self.resume(valid[0])['revision'],1)

    def test_legacy_and_unknown_database_preserved(self):
        legacy=self.root/'legacy.sqlite3'
        old=TechnologyProgressStore(legacy,KEY,clock=lambda:self.now)
        s=old.start(PROFILE,'computing',seed=2)
        old_bytes=legacy.read_bytes()
        unknown=self.root/'unknown'
        unknown.mkdir(mode=0o700)
        occupied=unknown/protected.FILENAME
        shutil.copyfile(legacy,occupied);occupied.chmod(0o600)
        with self.assertRaisesRegex(ValueError,'unrecognized'):
            protected.ProtectedTechnologyProgressStore(unknown,KEY,clock=lambda:self.now)
        self.assertEqual(occupied.read_bytes(),old_bytes)
        self.assertEqual(legacy.read_bytes(),old_bytes)
        self.assertEqual(old.resume(PROFILE,s['session_id'])['revision'],0)

    def test_swapped_database_refused_during_live_access(self):
        self.start()
        separate=self.root/'separate'
        other=protected.ProtectedTechnologyProgressStore(separate,KEY,clock=lambda:self.now)
        other.start(PROFILE,'ai')
        replacement=separate/protected.FILENAME
        blob=replacement.read_bytes()
        shutil.copyfile(replacement,self.dbfile)
        with self.assertRaisesRegex(ValueError,'metadata changed'):
            self.start()
        self.assertEqual(self.dbfile.read_bytes(),blob)


if __name__=='__main__':
    unittest.main()
