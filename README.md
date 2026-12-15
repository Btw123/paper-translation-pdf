# paper-translation-pdf

将英文论文翻译并重排为可搜索、复制和打印的简体中文 PDF。适合在 Codex 中阅读 Zotero 文献、整理长篇综述，或将已有 Markdown 译稿排成 A4 单栏文档。

[下载技能安装包](https://github.com/Btw123/paper-translation-pdf/raw/refs/heads/main/paper-translation-pdf.zip) · [本地取文与续译](references/local.md) · [图表裁剪与排版](references/rendering.md)

## 快速开始

1. 下载上方 ZIP 并解压。将整个 `paper-translation-pdf` 文件夹放入 `~/.codex/skills/`。Windows 下确认入口文件为 `%USERPROFILE%\.codex\skills\paper-translation-pdf\SKILL.md`。
2. 在运行脚本的 Python 环境中安装依赖。推荐使用 Python 3.12。

   ```shell
   python -m pip install pymupdf reportlab
   ```

3. 确认系统提供宋体、黑体及 Times New Roman 常规和粗体。渲染器默认读取 Windows 字体目录。其他环境可用 `--fonts` 指向包含 `simsun.ttc`、`simhei.ttf`、`times.ttf` 和 `timesbd.ttf` 的目录。
4. 在 Codex 中打开能访问论文的工作区，新建对话并输入以下任一请求。

**按文件翻译**

> 使用 $paper-translation-pdf 将附件中的英文论文完整翻译成简体中文 PDF。保留公式编号、原图表和文内引文，翻译图注，参考文献保留原文。

**按 Zotero 题名翻译**

> 使用 $paper-translation-pdf，在 D:/Zotero 中查找《CO2 sequestration in geological formations: Insights into mineral reactions and reservoir dynamics》，生成可检索的中文单栏 PDF。

将示例路径和题名换成自己的文献库与论文。按题名搜索时，脚本先匹配文件名，再核对 PDF 元数据或首页。文件名被截断、存在同名文献时，直接提供原文 PDF 路径最可靠。

## 工作方式

当前模型负责逐段翻译与校对。Python 脚本负责定位文件、拆分原文、检查进度、合并译稿和排版。默认无需额外的翻译服务密钥。

- **取文**　只读访问 Zotero 附件。可复用匹配的 MinerU 解析包，从原 PDF 裁出缺失的图表及公式。
- **续译**　英文和中文分段分别保存到工作目录的 `en/` 与 `zh/`。中断后提供原工作目录即可继续。
- **排版**　正文使用可选择的字体文字。图表和独立公式以局部图像嵌入，图注单独排为中文文字。图内标签保留原图语言。

## 手动运行脚本

在仓库根目录运行以下命令。首次取文时，使用尚未创建的工作目录。

```shell
python scripts/prepare.py work --pdf "original.pdf"
python scripts/prepare.py work --status
```

也可将 `--pdf "original.pdf"` 换为 `--root "D:/Zotero" --title "完整英文题名"`。如需跳过解析包，添加 `--pdf-only`。

请让 Codex 按 `work/en/` 的编号在 `work/zh/` 写入同名译稿。对照原页核实 `candidates.json` 中的候选框，合并多子图、补全公式编号，按[排版说明](references/rendering.md)编写 `work/crops.json` 并插入素材标记。纯文字稿可省略素材清单及下方的 `--assets` 参数。

```shell
python scripts/prepare.py work --assemble
python scripts/render.py work/translated.md --source "original.pdf" --assets work/crops.json -o "translated-zh.pdf"
```

合并和渲染会保护已有输出。重做时先另存旧合并稿，并指定新的 PDF 文件名。

## 如何检查成品

进度统计用于定位缺批、空稿和部分未翻译内容。交付前还需对照原文检查双栏阅读顺序、跨页句子、数值、单位和引文，逐页查看图注与公式是否完整，并试选、复制和搜索中文正文。扫描件需先进行 OCR 并校订。

完整执行流程见 [SKILL.md](SKILL.md)。
