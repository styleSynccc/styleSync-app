from pathlib import Path
from PIL import Image, ImageOps
import cv2
import numpy as np

base = Path(__file__).resolve().parent
src = base.parents[1] / 'apps/mobile_app/assets/images'
def crop(name, source, bounds):
    im = Image.open(src / source).convert('RGB')
    im.crop(bounds).save(base / (name+'.png'))
crop('look-a','vton done generate.png',(82,179,363,679))
crop('look-b','ai inspo mirror wit clotes.png',(109,220,393,738))
# Isolate the photographed figure from the uniform in-app portrait background.
for key in ['look-a','look-b']:
    im = cv2.imread(str(base / (key+'.png')))
    h,w = im.shape[:2]
    if key=='look-a':
        im[454:,174:] = im[453,260]
    mask = np.zeros((h,w),np.uint8)
    cv2.grabCut(im,mask,(10,5,w-20,h-10),np.zeros((1,65),np.float64),np.zeros((1,65),np.float64),5,cv2.GC_INIT_WITH_RECT)
    alpha = np.where((mask==1)|(mask==3),255,0).astype('uint8')
    alpha = cv2.GaussianBlur(alpha,(3,3),.5)
    rgba = Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)).convert('RGBA')
    rgba.putalpha(Image.fromarray(alpha))
    rgba.crop(rgba.getbbox()).save(base/(key+'-cut.png'))
for key,path in {'shirt':'tops/buttonup_beige.png','denim':'pants/jeans_blue.png','sneaker':'shoes/converse_black.png','lettering':'stylesync_letterings.png','mark':'stylesync_logo_colors.png'}.items():
    im=Image.open(src/path).convert('RGBA')
    bounds=im.getbbox()
    if bounds: im=im.crop(bounds)
    im.thumbnail((750,750))
    im.save(base/(key+'.png'))

