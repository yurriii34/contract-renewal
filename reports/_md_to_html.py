# -*- coding: utf-8 -*-
"""把安全/测试报告 md 转成符合 workbuddy-docx 规范的单文件 HTML。

规则：
- md 的一级 # 标题 = 文档标题 -> 封面 div（不用 h1）
- md 的 ## = 章级 h1；### = h2；#### = h3
- 封面 + 正文分节，正文页码从 1 重起，页眉页脚
- 宋体 12pt，正文 text-indent:2em，表格 thead/tbody
"""
import sys, re, html
import markdown

STYLE = """
:root{
  --ff-body:"SimSun","宋体",serif;
  --ff-head:"SimHei","黑体",sans-serif;
  --ff-mono:"Consolas","Courier New",monospace;
  --fs-body:12pt; --fs-cover-title:30pt; --fs-cover-sub:14pt;
  --fs-h1:16pt; --fs-h2:14pt; --fs-h3:12.5pt;
  --fs-table:10.5pt; --fs-code:10pt; --fs-code-sm:9.5pt;
  --fs-cover-meta:11pt; --fs-cover-note:10pt; --fs-quote:11pt; --fs-furniture:9pt;
  --fw-bold:700;
  --color-text:#1a1a1a; --color-sub:#555; --color-muted:#888;
  --color-brand:#1f4e79; --color-ink:#1a1a1a; --color-h3:#333;
  --color-line:#c9d4e0; --color-head:#eaf1f8; --color-zebra:#f7f9fc;
  --color-code-bg:#f2f4f7; --color-pre-bg:#f5f7fa; --color-quote-bg:#f7f9fc;
}
@page { margin:2.2cm 2.0cm 2.0cm 2.0cm;
  @top-right { content:"合同续签与变更交接智能体系统 · 报告"; font-size:var(--fs-furniture); color:var(--color-muted); }
  @bottom-center { content:"第 " counter(page) " 页"; font-size:var(--fs-furniture); color:var(--color-muted); }
}
@page cover { margin:2.2cm 2.0cm 2.0cm 2.0cm;
  @top-right { content:none; } @bottom-center { content:none; }
}
section[role="cover"] { page: cover; }
body{ font-family:var(--ff-body); font-size:var(--fs-body); color:var(--color-text); line-height:1.7; }
p{ font-family:var(--ff-body); font-size:var(--fs-body); text-indent:2em; margin:0.5em 0; }
h1{ font-family:var(--ff-head); font-size:var(--fs-h1); color:var(--color-brand);
    border-bottom:2px solid var(--color-brand); padding-bottom:6px; margin:1.4em 0 0.7em; page-break-after:avoid; }
h2{ font-family:var(--ff-head); font-size:var(--fs-h2); color:var(--color-brand); margin:1.1em 0 0.5em; page-break-after:avoid; }
h3{ font-family:var(--ff-head); font-size:var(--fs-h3); color:var(--color-h3); margin:0.9em 0 0.4em; page-break-after:avoid; }
ul,ol{ margin:0.5em 0 0.5em 2em; }
li{ font-family:var(--ff-body); font-size:var(--fs-body); margin:0.25em 0; }
table{ width:100%; border-collapse:collapse; margin:0.8em 0; font-size:var(--fs-table); }
th,td{ border:1px solid var(--color-line); padding:6px 8px; vertical-align:top; text-align:left; }
th{ background:var(--color-head); font-family:var(--ff-head); font-weight:bold; color:var(--color-brand); }
tr:nth-child(even) td{ background:var(--color-zebra); }
caption{ font-size:var(--fs-table); color:var(--color-sub); text-align:left; margin-bottom:4px; }
code{ font-family:var(--ff-mono); font-size:var(--fs-code); background:var(--color-code-bg); padding:1px 4px; border-radius:3px; }
pre{ background:var(--color-pre-bg); border:1px solid var(--color-line); border-left:3px solid var(--color-brand);
     padding:10px 12px; margin:0.8em 0; text-indent:0; page-break-inside:avoid; }
pre code{ background:none; padding:0; font-size:var(--fs-code-sm); line-height:1.5; }
blockquote{ border-left:3px solid var(--color-brand); background:var(--color-quote-bg); margin:0.8em 0; padding:8px 14px; }
blockquote p{ text-indent:0; color:var(--color-sub); font-size:var(--fs-quote); margin:0.2em 0; }
strong{ font-weight:bold; }
.cover-title{ font-family:var(--ff-head); font-size:var(--fs-cover-title); font-weight:var(--fw-bold);
  color:var(--color-brand); text-align:center; margin-top:5.5cm; line-height:1.4; }
.cover-sub{ font-family:var(--ff-body); font-size:var(--fs-cover-sub); color:var(--color-sub); text-align:center; margin-top:1cm; line-height:2; }
.cover-meta{ font-family:var(--ff-body); font-size:var(--fs-cover-meta); color:var(--color-sub); text-align:center; margin-top:3cm; line-height:1.9; }
.cover-note{ font-family:var(--ff-body); font-size:var(--fs-cover-note); color:var(--color-muted); text-align:center; margin-top:2cm; }
"""

def convert(md_path, out_html, doc_title, subtitle_lines, meta_lines, note):
    raw = open(md_path, encoding="utf-8").read()
    # 拆分：第一段 # 标题作为文档标题，其余为正文
    lines = raw.split("\n")
    body_start = 0
    for i, ln in enumerate(lines):
        if ln.startswith("# "):
            body_start = i + 1
            break
    body_md = "\n".join(lines[body_start:])
    # 文档标题已由封面承载，正文 ## -> h1(章级), ### -> h2, #### -> h3
    # markdown 库默认 #->h1，故去掉一级：##->#, ###->##, ####->###
    shifted = re.sub(r'^(#{2,6}) ', lambda m: m.group(1)[1:] + ' ', body_md, flags=re.M)
    body_html = markdown.markdown(shifted, extensions=["tables", "fenced_code", "sane_lists"])
    cover = f"""
  <section role="cover">
    <p class="cover-title">{html.escape(doc_title)}</p>
    <p class="cover-sub">{html.escape(subtitle_lines)}</p>
    <div class="cover-meta"><br>{'<br>'.join(html.escape(x) for x in meta_lines)}</div>
    <p class="cover-note">{html.escape(note)}</p>
  </section>"""
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="docx-page-size" content="A4">
<title>{html.escape(doc_title)}</title>
<style>{STYLE}</style>
</head>
<body>{cover}
  <section role="body" data-page-restart="1">
{body_html}
  </section>
</body>
</html>"""
    open(out_html, "w", encoding="utf-8").write(doc)
    print("written:", out_html, "len:", len(doc))

if __name__ == "__main__":
    cfg = {
        "安全报告.md": dict(
            title="合同续签与变更交接智能体系统",
            sub="综合项目安全报告（SBOM · SCA · OpenSSF Scorecard）",
            meta=["项目仓库：github.com/yurriii34/contract-renewal",
                  "版本 v1.0　|　报告日期：2026-12-18", "许可：MIT　|　FDE 培训演练项目"],
            note="性质声明：全部业务数据为合成演练事实，非真实客户系统。"),
        "测试报告.md": dict(
            title="合同续签与变更交接智能体系统",
            sub="全系统测试报告（65 用例 · 100% 通过）",
            meta=["项目仓库：github.com/yurriii34/contract-renewal",
                  "版本 v1.0　|　报告日期：2026-12-18", "环境：Python 3.13.14 / qwen2.5:0.5b"],
            note="性质声明：全部测试数据为合成演练事实，非真实客户系统。"),
    }
    name = sys.argv[1]
    c = cfg[name]
    convert("reports/" + name, "reports/" + name.replace(".md", ".html"),
            c["title"], c["sub"], c["meta"], c["note"])
