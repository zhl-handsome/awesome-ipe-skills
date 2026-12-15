"""Build a movable offline DEMMS case gallery from UTF-8 JSON and local evidence."""
import json,sys
from pathlib import Path
from html import escape
from urllib.parse import quote
from PIL import Image
def build(path):
 path=Path(path).resolve()
 root=path.parent
 obj=json.loads(path.read_text(encoding='utf-8-sig'))
 def h(v):
  if not isinstance(v,str) or not v.strip():raise ValueError(repr(v))
  return escape(v)
 def link(src,motion=False):
  p=(root/src).resolve()
  rel=p.relative_to(root)
  if not p.is_file():raise FileNotFoundError(p)
  if motion:
   with Image.open(p) as im:
    if im.format!='GIF' or im.n_frames<2:raise ValueError(src)
    im.seek(im.n_frames-1); im.load()
  return quote(rel.as_posix())
 cases=obj['cases']
 if not cases:raise ValueError('cases')
 status=['通过','关注','异常','待验证']
 blocks=[]
 for j,c in enumerate(cases,1):
  state=status.index(c['status'])
  items=c.get('variants',[])
  if not items and state!=3:raise ValueError('缺少证据')
  buttons=[];panels=[]
  for i,v in enumerate(items):
   title=h(v['name'])
   buttons.append(f'<button aria-pressed="{str(i==0).lower()}" onclick="pick(this,{i})">{title}</button>')
   evidence=' '.join(f'<a href="{link(p)}">{h(k)}</a>' for k,p in v['files'].items())
   if not evidence:raise ValueError('缺少数据链接')
   gif=v.get('gif')
   media=''
   if gif:
    media=f'<img alt="{title}" loading="lazy" data-src="{link(gif,True)}"><button onclick="play(this.previousElementSibling)">重播</button>'
   elif v.get('kind')!='static':raise ValueError('动态算例缺 GIF')
   panels.append(f'<section {"" if not i else "hidden"}>{media}<p>{h(v["result"])}</p>{evidence}</section>')
  blocks.append(f'<article id="case-{j}" data-state="{state}"><b>{j:02} · {status[state]}</b><h2>{h(c["title"])}</h2><p>{h(c["purpose"])}</p><strong>{h(c["verdict"])}</strong><div>{"".join(buttons)}</div>{"".join(panels)}</article>')
 filters='<button onclick="filterBy(-1)">全部 '+str(len(cases))+'</button>'+''.join(f'<button onclick="filterBy({i})">{s} {sum(c["status"]==s for c in cases)}</button>' for i,s in enumerate(status))
 title=h(obj['title'])
 page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+title+'''</title><style>
 body{font:16px/1.65 system-ui,sans-serif;margin:auto;padding:4vw;max-width:1050px;background:#f1f5f8;color:#163047;overflow-wrap:anywhere}h1,h2{line-height:1.25}article,nav{padding:1.4em;background:white;border-radius:12px;margin:1em 0}nav{position:sticky;top:0;padding:.4em;box-shadow:0 3px 15px #1231}button,a{font:inherit;cursor:pointer;border:0;border-radius:6px;padding:5px 10px;margin:3px;color:#096465;background:#e7f4f1;display:inline-block}button[aria-pressed=true],button:hover{background:#08585f;color:white}img{width:100%;display:block;margin-top:1em}b{color:#096465}[data-state="1"] b{color:#955405}[data-state="2"] b{color:#bb3626}[data-state="3"] b{color:#647384}div{margin-top:.8em}strong{white-space:pre-line}section p{white-space:pre-line}</style><h1>'''+title+'</h1><p>'+h(obj['summary'])+'</p><a href="'+link(obj['notes'])+'">方法、数据与复现说明</a><nav>'+filters+'</nav>'+''.join(blocks)+'''
<script>
function play(img){const fresh=img.cloneNode();fresh.src=img.dataset.src+'#'+performance.now();img.replaceWith(fresh)}
function pick(b,i){const a=b.closest('article');a.querySelectorAll('div button').forEach((x,j)=>x.setAttribute('aria-pressed',i===j));a.querySelectorAll('section').forEach((p,j)=>{p.hidden=i!==j;const img=p.querySelector('img');if(img&&!p.hidden)play(img)})}
function filterBy(n){document.querySelectorAll('article').forEach(a=>a.hidden=n>=0&&+a.dataset.state!==n);window.scrollTo(0,0)}
document.querySelectorAll('section:not([hidden]) img').forEach(play)
</script></html>'''
 path.with_suffix('.html').write_text(page,encoding='utf-8')
if __name__=='__main__':build(sys.argv[1])
