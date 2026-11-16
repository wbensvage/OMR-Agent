"""Download the five CPU ONNX archives used by pinned homr, recording asset hashes."""
import hashlib
import json
from pathlib import Path
import urllib.request
import ssl
import certifi
import zipfile

from omr_agent.config import paths

NAMES = [
 'segnet_308-3296ccd40960f90ca6ab9c035cca945675d30a0f',
 'encoder_pytorch_model_509-2293bba14bfea47d9d28411339362af15fce4c31',
 'decoder_pytorch_model_509-2293bba14bfea47d9d28411339362af15fce4c31',
 'staff_relations_pdmx2-cc40992a36690003f7ed2bebe197016f19242fa6',
 'staff_pieces_h1-165e413e0edb2d8d2486e2bface8f345e6641ec9',
]


def main():
    urllib.request.install_opener(urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where()))))
    root=Path(paths()['weights_root'])/'homr'
    root.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen('https://api.github.com/repos/liebharc/homr/releases/tags/onnx_checkpoints',timeout=30) as response:
        assets={a['name']:a for a in json.load(response)['assets']}
    records=[]
    for name in NAMES:
        asset=assets[name+'.zip']; archive=root/asset['name']
        if not archive.exists() or archive.stat().st_size!=asset['size']:
            print('download',asset['name'],asset['size'],flush=True)
            with urllib.request.urlopen(asset['browser_download_url'],timeout=60) as response, archive.open('wb') as output:
                while chunk:=response.read(1024*1024):
                    output.write(chunk)
        with archive.open('rb') as source:
            digest=hashlib.file_digest(source,'sha256').hexdigest()
        official=asset.get('digest')
        if official and official!='sha256:'+digest:
            raise ValueError('Archive checksum mismatch')
        if archive.stat().st_size!=asset['size']:
            raise ValueError('Archive size mismatch')
        files={}
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                if Path(info.filename).name!=info.filename or not info.filename.startswith(name+'.onnx'):
                    raise ValueError(f'Unexpected archive member {info.filename}')
                target=root/info.filename
                with z.open(info) as source, target.open('wb') as output:
                    while chunk:=source.read(1024*1024):
                        output.write(chunk)
                with target.open('rb') as source:
                    files[info.filename]=hashlib.file_digest(source,'sha256').hexdigest()
        records.append({'asset_id':asset['id'],'url':asset['browser_download_url'],'bytes':asset['size'],
                        'sha256':digest,'official_digest':official,'files':files})
    (root/'SHA256.json').write_text(json.dumps(records,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
