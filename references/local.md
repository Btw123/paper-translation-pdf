# 本地取文与续译

## 来源核验

用户明确指定的 PDF 或带素材的 Markdown 优先。仅给题名或键时，沿用 zotero-data-fetcher 的只读身份核验和 zotero-fulltext-archiver 的全文复用规则。安装了这两个技能时可查阅相应 SKILL.md。翻译任务只读取相关材料，无需启动入库、生成笔记或改写 Zotero 和 Vault。

1. 从指定目录、当前工作区、ZOTERO_DATA_DIR 或已有文献工作流 config.toml 的 zotero_data_dir、vault_root 定位库。区分父键 zotero_key、PDF 附件键 pdf_key 与解析包附件键。按键优先用可用的 Zotero 连接或只读查询确认父子关系。已有 03fulltext/<collection>/<父键>.md 时核实 frontmatter 双键、首中尾正文和图片链接，合格即可复用，回原 PDF 校图和公式。
2. 库被锁或连接不可用时，直接在 storage 下按规范化题名搜索 PDF，再核对内嵌题名或首页。工具仅匹配文件名中包含完整规范化题名的文件。截断名、别名或键查询可通过附件记录、解析包 _llm_source.json 或 PDF 首页定位，再用 --pdf。多候选按 DOI、作者、年份和原页消歧，无法消歧才询问。不要推测父键。
3. 同名 ZIP 可能在另一附件目录。核对 _llm_source.json 的 attachmentKey、sourceFilename 和已知 parentItemKey。ZIP 仅有 full.md 和坐标、缺 images 时，直接从 PDF 裁图。核查章节、首中尾及页码映射，解析遗漏、错序、乱码和公式断裂以 PDF 补正。若包损坏、格式不兼容或身份不符，独立核实原 PDF 后用 --pdf-only。缓存及精读笔记只作辅助。

## 操作

以下路径相对技能目录。用可写的独立工作目录，禁止在 storage 内生成中间文件。Windows 终端先设 $env:PYTHONIOENCODING='utf-8'。先用 python -c "import pymupdf, reportlab" 验证环境。默认解释器缺包时，检查 Codex 自带运行时，验证可用后将各命令中的 python 换成下方的调用方式。

~~~powershell
& "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -c "import pymupdf, reportlab"
~~~

~~~powershell
python scripts/prepare.py D:/Zotero/tmp/pdfs/paper-work --root D:/Zotero --title '完整论文题名'
~~~

也可将 --root 和 --title 换成 --pdf '原文路径'。已确认父键时加 --parent 父键，非同名包用 --cache '解析包路径'。脚本只读源文件，生成 source.json、en/、zh/ 和 candidates.json。未找到包时按 PDF 文本层分批，须对照原页修正栏序并手工补建裁剪清单。已有合格 Markdown 可以直接按章节建立对应工作副本，使用原有素材与渲染流程。

1. 用 python scripts/prepare.py 工作目录 --status 定位下一批。逐一读取 en/ 的编号文件，在 zh/ 写同名译稿。每批检查上一批末尾和下一批开头，合并跨页断句，避免遗漏或重复。保留段落、引文和量纲，转换行内上下标，核对参考文献乱码。目录页码更新为译本页码或明确标注原页码。中断后核对 source.json 与原件，复查最后一批，继续缺失的编号。无需重新取文。状态检查会标出整批照搬的长正文、空文件和部分占位符，无法判定译义。无 Markdown 参考文献标题时，可为纯参考文献批次补上中文标题或整理原文断行。
2. candidates.json 的键是解析块索引。按原页核实图表号、公式号、裁剪框，排除期刊标志，合并共用图注的子图，补入漏识别项。编号公式已尝试向右扩框，仍须目检。将确认项写入 crops.json，按[渲染说明](rendering.md)填写中文 caption 并在译稿放置对应标记。
3. 用下列命令合并、渲染。合并检查原件哈希、缺批、空批及替换字符。按原文逐节核对译义和完整性，不能仅凭文件数量验收。复核修改时将旧合并稿另存，再重新合并，输出新文件名。

~~~powershell
python scripts/prepare.py D:/Zotero/tmp/pdfs/paper-work --assemble
python scripts/render.py D:/Zotero/tmp/pdfs/paper-work/translated.md --source '原文路径' --assets D:/Zotero/tmp/pdfs/paper-work/crops.json -o D:/Zotero/output/pdf/论文中文单栏.pdf
~~~
