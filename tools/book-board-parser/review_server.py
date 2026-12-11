#!/usr/bin/env python3
"""Serve an editable local review page for parser failures.

Run review_failures.py first, then this command. Saving creates an overrides
file consumed by backend/cmd/importparsedboards on its next --apply run.
"""

from __future__ import annotations

import argparse
import json
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


PAGE = """<!doctype html><meta charset=utf-8><title>Board parser review</title>
<style>body{margin:24px;background:#f4f3ef;color:#282724;font:15px system-ui}main{max-width:1180px;margin:auto}.card{display:grid;grid-template-columns:250px minmax(280px,1fr) minmax(290px,1fr);gap:18px;background:#fff;border-radius:10px;padding:16px;margin:14px 0;box-shadow:0 1px 3px #0002}img{width:100%;border:1px solid #ddd}.label{font-size:12px;color:#6d6962;margin:0 0 5px}.meta{color:#6d6962;font-size:13px}.row{display:flex;gap:10px;margin:10px 0;align-items:center}input,select,button{font:inherit;padding:7px}input{flex:1;min-width:0}input[readonly]{background:#f1f0ed;color:#625f58}button{background:#478ed5;color:white;border:0;border-radius:6px;font-weight:600;cursor:pointer}#status{position:sticky;bottom:10px;background:#282724;color:#fff;padding:10px;border-radius:6px;display:inline-block}.empty{background:#fff;padding:18px;border-radius:8px}@media(max-width:850px){.card{grid-template-columns:1fr}}.board{display:grid;grid-template-columns:repeat(8,1fr);width:min(100%,360px);aspect-ratio:1;border:2px solid #555}.sq{display:flex;align-items:center;justify-content:center;font-size:32px;line-height:1;cursor:pointer;user-select:none}.sq.l{background:#f0d9b5}.sq.d{background:#b58863}.sq.w{color:#fff;text-shadow:0 0 2px #000,0 0 2px #000,0 0 2px #000}.sq.b{color:#000}.pal{display:flex;flex-wrap:wrap;gap:4px;margin:10px 0}.pc{width:34px;height:34px;display:flex;align-items:center;justify-content:center;font-size:24px;background:#eee;border:2px solid transparent;border-radius:6px;cursor:pointer}.pc.on{border-color:#478ed5;background:#dbe9f8}button.alt{background:#8a867d}[fen]{font-family:monospace;word-break:break-all}</style>
<main><h1>Board parser review</h1><p>Correct only the diagrams listed below by editing the board directly. A saved, checked item will be included by the Neon importer; unchecked items remain excluded.</p><div id=cards></div><div id=status>Loading…</div></main>
<script>
const cards=document.querySelector('#cards'),status=document.querySelector('#status');
async function save(item){const res=await fetch('/api/overrides',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(item)});status.textContent=res.ok?'Saved '+item.diagram:'Save failed';}
const GLY={K:'♔',Q:'♕',R:'♖',B:'♗',N:'♘',P:'♙',k:'♚',q:'♛',r:'♜',b:'♝',n:'♞',p:'♟'};
function parse(pl){const g=Array(64).fill('');if(!pl)return g;let i=0;for(const ch of pl){if(ch==='/')continue;if(/[1-8]/.test(ch))i+=+ch;else{if(i<64)g[i]=ch;i++}}return g}
function toPlacement(g){const rows=[];for(let r=0;r<8;r++){let o='',n=0;for(let f=0;f<8;f++){const c=g[r*8+f];if(c){if(n)o+=n;n=0;o+=c}else n++}if(n)o+=n;rows.push(o)}return rows.join('/')}
fetch('/api/queue').then(r=>r.json()).then(({items})=>{if(!items.length){cards.innerHTML='<div class=empty>No review items.</div>';status.textContent='Nothing to review';return}items.forEach(item=>{const e=document.createElement('section');e.className='card';e.innerHTML=`<div><p class=label>Board crop</p><img src="/${item.crop}" alt="${item.diagram} board"></div><div><p class=label>Turn-marker context</p><img src="/${item.context}" alt="${item.diagram} context"><p class=meta>Book p. ${item.bookPage} · chapter PDF p. ${item.chapterPDFPage}</p></div><div><h2>Diagram ${item.diagram}</h2><p>${item.reason}</p><p class=label>Click a piece below, then click squares to place it. Click a square holding the same piece to clear it.</p><div class=board></div><div class=pal></div><div class=row><button class=alt data-a=reset>Reset to parsed</button><button class=alt data-a=clear>Clear board</button></div><label class=row>Whose turn <select class=side><option value="">Choose</option><option value=w>White</option><option value=b>Black</option></select></label><label class=row><input type=checkbox class=accepted ${item.accepted?'checked':''}> Accept this correction</label><p class=meta fen></p><button class=save>Save</button></div>`;
const side=e.querySelector('.side'),boardEl=e.querySelector('.board'),pal=e.querySelector('.pal'),fenEl=e.querySelector('[fen]');
side.value=item.sideToMove||'';
let grid=parse(item.piecePlacement),sel='P';
function draw(){boardEl.innerHTML='';grid.forEach((c,i)=>{const q=document.createElement('div');q.className='sq '+(((i>>3)+i)%2?'d':'l');if(c){q.textContent=GLY[c];q.classList.add(c===c.toUpperCase()?'w':'b')}q.onclick=()=>{if(sel==='x'||grid[i]===sel)grid[i]='';else grid[i]=sel;draw()};boardEl.append(q)});const kings=['K','k'].map(k=>grid.filter(c=>c===k).length);fenEl.textContent=toPlacement(grid)+(kings[0]===1&&kings[1]===1?'':' ⚠ needs one king of each colour')}
function drawPal(){pal.innerHTML='';[...'KQRBNPkqrbnp','x'].forEach(c=>{const b=document.createElement('div');b.className='pc'+(c===sel?' on':'');b.textContent=c==='x'?'✕':GLY[c];b.onclick=()=>{sel=c;drawPal()};pal.append(b)})}
e.querySelector('[data-a=reset]').onclick=()=>{grid=parse(item.piecePlacement);draw()};
e.querySelector('[data-a=clear]').onclick=()=>{grid=Array(64).fill('');draw()};
e.querySelector('.save').onclick=()=>{const acc=e.querySelector('.accepted');if(side.value&&!acc.checked)acc.checked=true;save({chapter:item.chapter,diagram:item.diagram,accepted:acc.checked,sideToMove:side.value,piecePlacement:toPlacement(grid)})};
draw();drawPal();cards.append(e)})}).catch(()=>status.textContent='Unable to load review queue');
</script>"""


def load_json(path: Path, fallback: dict) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fallback


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--queue", default="tools/book-board-parser/work/review/queue.json")
    cli.add_argument("--overrides", default="tools/book-board-parser/work/review/overrides.json")
    cli.add_argument("--port", type=int, default=8787)
    args = cli.parse_args()
    queue_path, overrides_path = Path(args.queue), Path(args.overrides)
    if not queue_path.exists(): cli.error(f"queue does not exist: {queue_path}; run review_failures.py first")

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *handler_args, **kwargs):
            super().__init__(*handler_args, directory=str(queue_path.parent), **kwargs)

        def do_GET(self) -> None:
            if urlparse(self.path).path == "/":
                encoded = PAGE.encode()
                self.send_response(HTTPStatus.OK); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(encoded))); self.end_headers(); self.wfile.write(encoded)
                return
            if urlparse(self.path).path == "/api/queue":
                queue = load_json(queue_path, {"items": []})
                overrides = {item["diagram"]: item for item in load_json(overrides_path, {"items": []}).get("items", [])}
                for item in queue.get("items", []): item.update(overrides.get(item["diagram"], {}))
                encoded = json.dumps(queue).encode()
                self.send_response(HTTPStatus.OK); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(encoded))); self.end_headers(); self.wfile.write(encoded)
                return
            super().do_GET()

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api/overrides": self.send_error(HTTPStatus.NOT_FOUND); return
            try:
                size = int(self.headers.get("Content-Length", "0")); incoming = json.loads(self.rfile.read(size))
                queue = load_json(queue_path, {"items": []}); valid = {item["diagram"] for item in queue.get("items", [])}
                if incoming.get("diagram") not in valid or incoming.get("sideToMove", "") not in {"", "w", "b"}: raise ValueError("invalid review item")
                saved = load_json(overrides_path, {"items": []}); existing = {item["diagram"]: item for item in saved.get("items", [])}; existing[incoming["diagram"]] = {key: incoming.get(key, "") for key in ("chapter", "diagram", "accepted", "piecePlacement", "sideToMove")}; overrides_path.parent.mkdir(parents=True, exist_ok=True); overrides_path.write_text(json.dumps({"items": list(existing.values())}, indent=2) + "\n", encoding="utf-8")
                self.send_response(HTTPStatus.NO_CONTENT); self.end_headers()
            except Exception as error:
                self.send_error(HTTPStatus.BAD_REQUEST, str(error))

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Review page: http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
