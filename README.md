# tex_parser

将论文 TeX 压缩包转换为：
- 面向 agent 的结构化 JSON（线性 blocks）
- 面向人类阅读的 Markdown（尽量按原文顺序保留内容）

## 功能

- 支持输入 `.zip`、`.tar`、`.tar.gz`、`.tgz`
- 自动检测主 TeX 文件（可通过参数覆盖）
- 递归展开 `\\input{}` / `\\include{}`
- 抽取语义块：section、paragraph、equation、figure、table、citation、environment/raw_latex
- 图像资源复制到输出目录并重写 Markdown 链接
- 未知环境容错：保留原始 LaTeX 并写入 warning

## 使用方式

```bash
python -m tex_parser <paper.zip> -o output
```

可选参数：

```bash
python -m tex_parser <paper.zip> -o output --main-tex main.tex --log-level DEBUG
```

## 输出

- `output/output.json`
- `output/output.md`
- `output/assets/*`（如有图片）

## JSON 顶层结构

```json
{
  "doc_meta": {},
  "blocks": [],
  "assets": [],
  "warnings": []
}
```

## 限制

- 当前重点是块级结构和保真，尚未做完整 LaTeX AST。
- 复杂表格会以原始 LaTeX 代码块保留。
- 资源路径解析以解压根目录为主，极端路径结构可能需要手动指定主文件。
