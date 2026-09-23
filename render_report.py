"""Render the generated report into portable HTML with embedded charts; stdlib only."""
from pathlib import Path
import base64
import html
import re

ROOT=Path(__file__).resolve().parent

def render(text,folder):
    lines=text.splitlines();parts=[];i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line:
            i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].strip().startswith('|'):
                cells=[c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',c.replace(' ','')) for c in cells):
                    rows.append(cells)
                i+=1
            content=''.join('<tr>'+''.join(f'<{"th" if n==0 else "td"}>{html.escape(c)}</{"th" if n==0 else "td"}>' for c in row)+'</tr>' for n,row in enumerate(rows))
            parts.append('<div class="table"><table>'+content+'</table></div>');continue
        match=re.fullmatch(r'!\[(.*?)\]\(([^)]+)\)',line)
        if match:
            path=(folder/match[2]).resolve()
            if not path.is_relative_to(folder.resolve()) or path.suffix!='.png':
                raise ValueError('Only local PNGs within report directory may be embedded')
            b64=base64.b64encode(path.read_bytes()).decode('ascii')
            parts.append(f'<figure><img alt="{html.escape(match[1],quote=True)}" src="data:image/png;base64,{b64}"></figure>')
        elif line.startswith('#'):
            level=len(line)-len(line.lstrip('#'))
            parts.append(f'<h{level}>{html.escape(line[level:].strip())}</h{level}>')
        elif line.startswith('- '):
            parts.append('<p class="item">'+html.escape(line[2:])+'</p>')
        else:
            parts.append('<p>'+html.escape(line)+'</p>')
        i+=1
    return '\n'.join(parts)

def main():
    source=ROOT/'results/report.md'
    text=source.read_text(encoding='utf-8')
    title=html.escape(text.splitlines()[0].lstrip('# '))
    css='''*{box-sizing:border-box}body{margin:0;background:#eef3f6;color:#1b3040;font:16px/1.8 "Microsoft YaHei",system-ui,sans-serif}main{max-width:1050px;margin:32px auto;background:white;padding:44px 55px;border-radius:18px;box-shadow:0 12px 45px #24405012}header{font-size:12px;letter-spacing:2px;color:#12758b;border-bottom:1px solid #dce7eb;padding-bottom:14px}h1{font-size:32px;line-height:1.35;margin:26px 0}h2{font-size:22px;margin-top:34px;border-left:4px solid #14829a;padding-left:12px}p{margin:14px 0}.table{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px;margin:20px 0}th{background:#163e51;color:white;text-align:left}th,td{padding:12px;border-bottom:1px solid #dae3e8}tr:nth-child(2n){background:#f2f7f9}figure{margin:28px 0}img{width:100%;height:auto}.item{padding-left:14px;border-left:2px solid #c1d8df}button{float:right;border:0;border-radius:6px;background:#12758b;color:white;padding:8px 14px;cursor:pointer}footer{font-size:12px;color:#647b86;border-top:1px solid #dce7eb;margin-top:30px;padding-top:14px}@media(max-width:700px){main{margin:0;padding:22px;border-radius:0}h1{font-size:26px}}@media print{body{background:white}main{margin:0;padding:0;box-shadow:none;max-width:none}button{display:none}h2{break-after:avoid}table,figure{break-inside:avoid}}'''
    document=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{css}</style></head><body><main><header>PUBLIC DATA · REPRODUCIBLE ANALYSIS<button onclick="window.print()">打印 / 保存 PDF</button></header>{render(text,source.parent)}<footer>报告由同目录的 report.md 生成；图表内嵌，可离线打开。统计结果见 summary.json，原始来源与版本见项目说明。学习作品 · AI 辅助实现。</footer></main></body></html>'''
    (source.parent/'report.html').write_text(document,encoding='utf-8')
    print('Rendered self-contained results/report.html')

if __name__=='__main__':
    main()
