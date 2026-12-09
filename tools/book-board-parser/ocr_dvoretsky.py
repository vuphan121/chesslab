import pypdfium2 as p, numpy as np, json, sys, os
from rapidocr_onnxruntime import RapidOCR
d=p.PdfDocument("book-sources/Endgames/Dvoretsky's Endgame Manual - Mark Dvoretsky.pdf")
o=RapidOCR()
out='tmp/dvoretsky/pages.json'
res=json.load(open(out)) if os.path.exists(out) else {}
for i in range(len(d)):
    if str(i+1) in res: continue
    img=np.array(d[i].render(scale=1.5).to_pil().convert('RGB'))[:,:,::-1]
    r,_=o(img)
    res[str(i+1)]=[[[int(c) for c in x[0][0]]+[int(c) for c in x[0][2]],x[1]] for x in (r or [])]
    if i%10==0: json.dump(res,open(out,'w')); print(i,flush=True)
json.dump(res,open(out,'w')); print('done')
