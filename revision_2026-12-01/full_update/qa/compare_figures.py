from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import pymupdf as pdf
import zipfile,io
f=Path(__file__).resolve().parent.parent
z=zipfile.ZipFile('C:/Users/A/Downloads/ESEM_26_Atlas (1).zip')
panels=['overview','RQ2_all_repo_pies','RQ2_llm_repo_pies','RQ2_language_functions','RQ3_vendors_top','RQ4_loadmode_cumulative_repositories','RQ4_loadmode_quarterly_repository_additions','RQ4_qtr_metrics_trend_cumulative']
def as_image(page,w):
    p=page.get_pixmap(matrix=pdf.Matrix(w/page.rect.width,w/page.rect.width),alpha=False)
    return Image.frombytes('RGB',(p.width,p.height),p.samples)
images=[]
for n in panels:
    doc=pdf.open(f/'source/Figures'/f'{n}.pdf')
    after=as_image(doc[0],850)
    if n=='overview':
        paper=pdf.open('C:/Users/A/Downloads/ESEM_26_Atlas.pdf')
        page=paper[3]
        clip=pdf.Rect(107.717, page.rect.height-603.841-342.75*.40671,107.717+975.75*.40671,page.rect.height-603.841)
        pm=page.get_pixmap(matrix=pdf.Matrix(850/clip.width,850/clip.width),clip=clip)
        before=Image.frombytes('RGB',(pm.width,pm.height),pm.samples)
    else:
        before=Image.open(io.BytesIO(z.read('Figures/'+n+'.png'))).convert('RGB')
        before=before.resize((850,round(850*before.height/before.width)), Image.Resampling.LANCZOS)
    images.append((before,after))
sheet=Image.new('RGB',(1740,60+sum(max(a.height,b.height)+48 for a,b in images)), '#ffffff'); d=ImageDraw.Draw(sheet);ft=ImageFont.truetype('C:/Windows/Fonts/timesbd.ttf',28); fs=ImageFont.truetype('C:/Windows/Fonts/times.ttf',23)
d.text((10,8),'Submitted manuscript',font=ft,fill='black');d.text((880,8),'1 December 2026',font=ft,fill='black')
y=55
for number,(a,b) in zip(['1','2a','2b','3','4','5a','5b','6'],images):
    d.text((10,y),'Figure '+number,font=fs,fill='#555555')
    y+=31
    sheet.paste(a,(10,y));sheet.paste(b,(880,y)); y+=max(a.height,b.height)+17
sheet.save(f/'qa/original-and-december.png')
sheet.thumbnail((1140,4000));sheet.save(f/'qa/original-and-december-preview.png')
