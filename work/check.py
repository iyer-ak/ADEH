from build import *
from PIL import Image,ImageDraw,ImageFont
from docx.text.paragraph import Paragraph
def new():
 global im,draw,y
 im=Image.new('RGB',(1224,1584),'white');draw=ImageDraw.Draw(im);y=72
def finish():
 print(i,y)
 im.resize((612,792)).save('work/test%d.png'%i)
def block(txt,x,y,w,sz,bold,spacing,cell=False):
 f=ImageFont.truetype('C:/Windows/Fonts/times'+('bd' if bold else '')+'.ttf',sz*2)
 l=''
 for s in txt.split()+['']:
  if not s or f.getlength(l+' '+s)>w*2:
   draw.text((x*2,y*2),l,'black',f);y+=sz*1.17*spacing;l=s
  else:l=(l+' '+s).strip()
 return y
i=1;new()
for e in D.iter_inner_content():
 if isinstance(e,Paragraph):
  if e.paragraph_format.page_break_before:finish();new();i+=1
  sty=e.style.name
  y+=11 if sty=='Heading 2' else 7 if e.runs[0].italic else 0
  y=block(e.text,72,y,464,10 if e.runs[0].italic else int(e.style.font.size.pt),sty!='Normal',1.05)+6
 else:
  for n,row in enumerate(e.rows):
   x=72;yy=y
   for j,c in enumerate(row.cells):
    w=c.width.pt
    draw.line((x*2,y*2,(x+w)*2,y*2),'gray')
    yy=max(yy,block(c.text,x+5,y+2.75,w-11,11,n*j==0,1.0)+2.75)
    x+=w
   y=yy
finish()

