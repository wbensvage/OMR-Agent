"""Two reference-free image-comparison implementations for an initial H2 probe.

Pixel: symmetric chamfer distance after ink-box normalisation.
Symbols: multiset distance of detector classes + note staff-position/dots/grace.
The latter is a visual-symbol proxy, not a complete symbolic musical interpretation.
"""
import collections
import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import distance_transform_edt
from functools import lru_cache
from omr_agent.config import load_yaml,REPO_ROOT


@lru_cache(maxsize=1)
def profile():
    return load_yaml(REPO_ROOT/'configs/judge/render_compare.yaml')


def pixel_distance(first, second):
    cfg=profile();width,height=cfg['pixel_shape'];threshold=cfg['ink_threshold']
    def normalise(path):
        im=Image.open(path).convert('L')
        ink=Image.fromarray(np.uint8(np.asarray(im)<threshold)*255)
        bbox=ink.getbbox()
        if bbox is None:
            return np.zeros((height,width),dtype=bool)
        cropped=im.crop(bbox)
        resized=ImageOps.pad(cropped,(width,height),method=Image.Resampling.LANCZOS,color=255,centering=(.5,0))
        return np.asarray(resized)<threshold
    a,b=normalise(first),normalise(second)
    if not a.any() or not b.any():
        return 0. if not a.any() and not b.any() else 1.
    return float((distance_transform_edt(~a)[b].mean()+distance_transform_edt(~b)[a].mean())/(2*np.hypot(*a.shape)))


def symbol_features(detections):
    counts=collections.Counter()
    for det in detections:
        if det['conf']<profile()['detector_confidence']:
            continue
        cls=det['cls']; family=cls.partition('_')[0]
        if family not in {'note','rest','mRest','accid','dynam','artic','ornam','fermata','trill','slur','tie','beam','tupletNum'}:
            continue
        attrs=det.get('attrs',{})
        key=(cls,attrs.get('staff_position','<na>'),attrs.get('dots','<na>'),attrs.get('grace','<na>'))
        counts['|'.join(map(str,key))]+=1
    return dict(counts)


def symbol_distance(first,second):
    a,b=collections.Counter(first),collections.Counter(second)
    total=sum(a.values())+sum(b.values())
    # Two failed/empty feature extractions cannot certify a perfect music match.
    return sum(((a-b)+(b-a)).values())/total if total else profile()['empty_symbol_evidence']
