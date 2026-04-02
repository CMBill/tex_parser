# tex_parser 文件架构文档

## 1. 项目定位

`tex_parser` 是一个将论文 TeX 压缩包转换为两类输出的命令行工具：

- 面向 agent 的结构化 JSON
- 面向人类阅读的 Markdown

它的核心目标不是完整还原 LaTeX 语法树，而是在保留原文信息的前提下，提取可消费的块级结构、引用、图片和参考文献。

## 2. 目录结构

```text
tex_parser/
  __main__.py
  __init__.py
  archive_loader.py
  asset_manager.py
  bibliography.py
  block_parser.py
  cli.py
  include_resolver.py
  json_writer.py
  markdown_renderer.py
  models.py

tests/
  test_e2e.py
  test_json_cleaning.py
README.md
```

## 3. 模块职责

### `tex_parser/cli.py`

这是主入口编排层，负责把整个转换流程串起来：

- 解析命令行参数
- 解压输入 archive
- 查找主 TeX 文件
- 展开 `\input{}` 和 `\include{}`
- 解析块结构
- 查找 `.bbl` 并构建参考文献映射
- 复制图片资源
- 组装最终 `ParseResult`
- 调用 JSON 和 Markdown 写出器

它不直接处理语义清洗，而是负责流程编排和结果汇总。

### `tex_parser/archive_loader.py`

负责 archive 层面的安全解压和主文件定位：

- 支持 `zip`、`tar`、`gz`、`tgz`、`tar.gz`
- 防止路径穿越的安全解压
- 自动选择最可能的主 TeX 文件
- 支持用户通过 `--main-tex` 指定入口文件

这是输入侧的第一层防线。

### `tex_parser/include_resolver.py`

负责把 TeX 中的 include 关系展开成一个线性文本流：

- 识别 `\input{}` 和 `\include{}`
- 递归读取被包含文件
- 防止 include 循环
- 返回合并后的 TeX 文本以及来源文件列表

这个模块将多文件 TeX 项目压缩为单一可解析文本。

### `tex_parser/block_parser.py`

负责将合并后的 TeX 文本切成块状结构，是整个解析链路的核心：

- 识别章节命令：`section`、`subsection`、`subsubsection`、`paragraph`
- 识别环境块：`abstract`、`figure`、`table`、公式环境等
- 提取段落文本
- 提取引用 key
- 记录 `source_span`
- 为块附加上下文信息，例如 `section_path`

这个模块输出的块是后续 JSON 和 Markdown 的共同数据源。

### `tex_parser/models.py`

定义核心数据模型：

- `SourceSpan`：源文件位置
- `Block`：文档块
- `ParseWarning`：解析警告
- `ParseResult`：整体结果容器

`Block.to_dict()` 负责把块序列化为 JSON 结构，并在当前实现中对 `text` 做面向 agent 的清洗，同时保留 `raw_text` 和 `latex` 作为原文追溯字段。

### `tex_parser/bibliography.py`

负责解析 `.bbl` 中的参考文献内容：

- 提取 `\bibitem` 对应的 citation key
- 清洗 BibTeX/LaTeX 参考文献包装命令
- 生成 `key -> text` 的参考文献映射

它的目标是把可读的最终参考文献信息提供给 JSON 和 Markdown 输出。

### `tex_parser/asset_manager.py`

负责图片资源处理：

- 根据 figure 中的 `\includegraphics{}` 路径定位资源
- 支持常见图片后缀补全
- 复制资源到输出目录的 `assets/`
- 更新 block 上的 `asset_path`
- 对找不到的资源产生 warning

它让 Markdown 中的图片引用和输出目录保持一致。

### `tex_parser/json_writer.py`

负责输出结构化 JSON：

- 组织 `doc_meta`
- 输出 `references`
- 输出 `citation_index`
- 序列化 `blocks`
- 写入 `assets` 和 `warnings`

当前 JSON 输出采用“双轨”设计：

- `text`：清洗后的 agent 可读文本
- `raw_text` / `latex`：原文与 TeX 追溯内容

### `tex_parser/markdown_renderer.py`

负责输出面向人类阅读的 Markdown：

- 章节转标题
- 公式转 `$$...$$`
- 图片转 Markdown 图片链接
- 引文转数字编号
- 输出参考文献列表

它更偏展示层，会尽量让文档在 Markdown 里可读。

### `tex_parser/__main__.py`

Python 包入口：

- 允许通过 `python -m tex_parser` 直接运行
- 直接转发到 `cli.main()`

### `tex_parser/__init__.py`

包级导出：

- 暴露 `main`
- 作为包的最小入口面

## 4. 数据流

```text
archive
  -> archive_loader.extract_archive
  -> find_main_tex
  -> include_resolver.resolve_tex
  -> block_parser.parse_blocks
  -> bibliography.parse/bibliography_map
  -> asset_manager.copy_assets
  -> ParseResult
  -> json_writer.write_json
  -> markdown_renderer.write_markdown
```

这条链路说明：

- 输入先被安全解压
- TeX 文件被展开为单线性文本
- 文本被分块并附加上下文
- 参考文献和图片资源被独立抽取
- 最终写出 JSON 和 Markdown

## 5. JSON 结构分层

当前输出 JSON 的顶层大致分为四类：

- `doc_meta`：文档级元信息，例如输入 archive、主 TeX、生成时间、标题
- `references`：编号参考文献列表
- `citation_index`：citation key 到编号的映射
- `blocks`：正文块数组

每个 block 通常包含：

- `id`
- `type`
- `text`
- `raw_text`
- `latex`
- `citations`
- `section_path`
- `source_span`

其中：

- `text` 是给 agent 直接消费的清洗文本
- `raw_text` 是尽量保留原文的 TeX 快照
- `latex` 是块的 TeX 容器内容

## 6. Markdown 输出特点

Markdown 侧更偏展示：

- 正文引文转换为数字引用
- 图片尽量转为本地 Markdown 图片
- 表格和复杂块保留 LaTeX fence
- 参考文献放到文末

它适合快速阅读，但不是唯一真源；真源仍然是 JSON 的块结构和原始 TeX 字段。

## 7. 测试结构

### `tests/test_e2e.py`

端到端测试，验证：

- archive 可以被正确处理
- JSON 和 Markdown 都会生成
- 图片输出正常
- 基本结构字段存在

### `tests/test_json_cleaning.py`

验证 JSON 清洗行为：

- `text` 字段会去掉无用 TeX 残留
- `raw_text` 仍保留原文
- `doc_meta` 不包含重复的引用数据
- `.bbl` 中的脏尾标记会被清理

## 8. 当前实现的边界

- 不是完整 LaTeX AST 解析器
- 复杂表格、嵌套宏和高度定制命令仍可能保留为原始 TeX
- 某些公式在清洗时可能只保留近似可读文本，而不是严格数学重建
- 资源路径解析依赖解压后的目录结构，极端 archive 可能需要手动指定主文件

## 9. 推荐维护顺序

如果后续要继续增强功能，建议按这个顺序改：

1. 先改 `block_parser.py`，因为它决定块级语义和原始结构
2. 再改 `models.py` 和 `json_writer.py`，因为它们决定 agent 输出格式
3. 然后改 `markdown_renderer.py`，因为它只影响人类阅读结果
4. 最后补 `tests/`，保证 JSON 清洗和输出稳定
