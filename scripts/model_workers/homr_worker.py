"""Pinned homr CPU worker; verified model paths, no automatic weight downloads.

Inputs are copied into the output directory because upstream writes XML beside images.
Source Verovio MusicXML references must never be overwritten by a recognizer.
"""
import argparse
import json
from pathlib import Path
import shutil
import time
import traceback


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--weights',required=True)
    ap.add_argument('--manifest',required=True)
    ap.add_argument('--out',required=True)
    args=ap.parse_args()
    weights=Path(args.weights).resolve()
    import onnxruntime as ort
    original=ort.InferenceSession.__init__
    def initialise(self,path_or_bytes,sess_options=None,*a,**kw):
        if sess_options is None:
            sess_options=ort.SessionOptions()
            sess_options.intra_op_num_threads=4
            sess_options.inter_op_num_threads=1
        return original(self,path_or_bytes,sess_options,*a,**kw)
    ort.InferenceSession.__init__=initialise
    ort.set_default_logger_severity(3)
    from homr.segmentation import config as seg
    seg.segnet_path_onnx=str(weights/Path(seg.segnet_path_onnx).name)
    from homr.transformer import configs
    init=configs.FilePaths.__init__
    def configure(self):
        init(self)
        self.encoder_path=str(weights/Path(self.encoder_path).name)
        self.decoder_path=str(weights/Path(self.decoder_path).name)
    configs.FilePaths.__init__=configure
    configure(configs.default_config.filepaths)
    from homr import staff_relations
    staff_relations.model_path=str(weights/Path(staff_relations.model_path).name)
    staff_relations.horizontal_model_path=str(weights/Path(staff_relations.horizontal_model_path).name)
    original_get=staff_relations.get_model
    def get_model(path=None):
        # Upstream captured model_path in the function's default argument at import.
        return original_get(path or staff_relations.model_path)
    staff_relations.get_model=get_model
    from homr.main import ProcessingConfig,process_image
    from homr.music_xml_generator import XmlGeneratorArguments
    config=ProcessingConfig(False,False,False,False,-1,False,False,False,False)
    out=Path(args.out).resolve(); out.mkdir(parents=True,exist_ok=True)
    copies=out/'images'; copies.mkdir(exist_ok=True)
    rows=[json.loads(s) for s in Path(args.manifest).read_text(encoding='utf8').splitlines()]
    with (out/'status.jsonl').open('a',encoding='utf8') as log:
        for row in rows:
            if 'skip' in row or (out/f"{row['id']}.musicxml").exists():
                continue
            image=copies/f"{row['id']}.png"
            shutil.copyfile(row['image'],image)
            started=time.monotonic(); status={'id':row['id'],'model':'homr_cpu','ort_threads':4}
            try:
                result=process_image(str(image),config,XmlGeneratorArguments())
                shutil.copyfile(result,out/f"{row['id']}.musicxml")
                status['ok']=True
            except Exception:
                status.update(ok=False,error=traceback.format_exc())
            status['seconds']=time.monotonic()-started
            log.write(json.dumps(status)+'\n'); log.flush()
            print(json.dumps(status),flush=True)


if __name__=='__main__':
    main()
