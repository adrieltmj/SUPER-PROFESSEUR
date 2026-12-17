"""Read-only verification of the exact V2 archive; never extract or execute it."""
import argparse
import hashlib
import json
import tarfile
from pathlib import PurePosixPath

EXPECTED = 'dc2d69e7c8a613bbd2956ee2d4eae168c601a19443d0e3751eb91bc23a888cba'
MANIFEST = 'e3108cd8f2103ca5df5de539830c2eae9494acbf62498016676a26b6b29bbff5'
PREFIX = 'result-v2/step-000240/'
REQUIRED = {PREFIX+'adapter_model.safetensors', PREFIX+'adapter_config.json', PREFIX+'checkpoint.json', 'v2-archive/report.json', 'reference.json', 'manifest.json'}
LIMIT = 16 * 1024 * 1024

def verify(path, expected=EXPECTED, manifest_sha=MANIFEST):
    if path.stat().st_size > LIMIT:
        raise ValueError('archive too large')
    files={}; seen=set(); total=0
    with tarfile.open(path,'r:gz') as archive:
        for member in archive:
            name=member.name
            p=PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or name in seen or len(seen)>=32:
                raise ValueError('unsafe or duplicate archive member')
            seen.add(name)
            if member.isdir(): continue
            if not member.isfile() or member.size<0:
                raise ValueError('non-regular archive member')
            total+=member.size
            if total>LIMIT: raise ValueError('uncompressed size limit')
            if name in REQUIRED:
                f=archive.extractfile(member)
                if f is None: raise ValueError('unreadable member')
                files[name]=f.read(member.size+1)
                if len(files[name])!=member.size: raise ValueError('truncated member')
    if not REQUIRED<=files.keys(): raise ValueError('required files missing')
    digest=hashlib.sha256(files[PREFIX+'adapter_model.safetensors']).hexdigest()
    if digest!=expected: raise ValueError('adapter hash mismatch')
    if hashlib.sha256(files['manifest.json']).hexdigest()!=manifest_sha:
        raise ValueError('corpus manifest hash mismatch')
    config=json.loads(files[PREFIX+'adapter_config.json'])
    if config.get('peft_type')!='LORA' or config.get('r')!=4 or config.get('lora_alpha')!=8 or set(config.get('target_modules',[]))!={'q_proj','v_proj'} or config.get('layers_to_transform')!=list(range(32,40)):
        raise ValueError('adapter configuration mismatch')
    checkpoint=json.loads(files[PREFIX+'checkpoint.json'])
    report=json.loads(files['v2-archive/report.json'])
    if checkpoint.get('steps')!=240 or checkpoint.get('adapter_sha256')!=digest or report.get('status')!='complete' or report.get('steps')!=240 or report.get('manifest_sha256')!=manifest_sha or report.get('checkpoint')!=checkpoint:
        raise ValueError('training report mismatch')
    ref=json.loads(files['reference.json'])
    if ref.get('origin')!='https://huggingface.co/Qwen/Qwen3-14B' or ref.get('revision')!='40c069824f4251a91eefaf281ebe4c544efd3e18' or ref.get('parameters')!=14768307200:
        raise ValueError('base reference mismatch')
    return {'verified':True,'steps':240,'adapter_sha256':digest,'manifest_sha256':manifest_sha,'archive_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'qualified':False}

if __name__=='__main__':
    from pathlib import Path
    parser=argparse.ArgumentParser(); parser.add_argument('archive',type=Path)
    print(json.dumps(verify(parser.parse_args().archive),indent=2))
