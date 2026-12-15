# 渲染与验收

使用装有 `reportlab` 和 `pymupdf` 的 Python。Windows 默认从系统 Fonts 目录读取 `simsun.ttc`、`simhei.ttf`、`times.ttf`、`timesbd.ttf`。可用 `--fonts` 指定持有这些字体的目录，缺字体时先解决依赖，不把正文转图。源文件保持独立，输出路径必须是新文件。

```powershell
python scripts/render.py translated.md -o translated.pdf --source original.pdf --assets crops.json
```

脚本接受 Markdown 段落、`#` 至 `####` 标题、数字列表、独占一行的本地图片及下列图件标记。正文以空行分段；公式、复杂表格用独立图件，行内上下标可写为 `<sub>2</sub>`、`<sup>2</sup>`。常见链接显示链接文字。不要把原论文的 HTML 表格或 LaTeX 显示公式直接交给此简明渲染器。

```markdown
# 储层反应研究

## 1 引言

CO<sub>2</sub> 会影响储层中的矿物平衡。

[[asset:eq-1]]

[[asset:fig-1]]
```

清单以标记 ID 为键。`page` 为从 1 开始的原 PDF 页码，`bbox` 为左上原点的千分比坐标 `[左, 上, 右, 下]`。可根据解析包坐标生成候选，必须检查原页后微调；方程解析框往往不含右侧编号。`width_mm` 可选，控制插入宽度；默认不超过原裁剪物理宽度和正文栏宽。`caption` 可选且与图绑定。也可用 `path` 引用清单所在目录的现有高清图，省略 `page` 和 `bbox`。多子图的布局由同一裁剪框保留。

```json
{
  "eq-1": {"page": 3, "bbox": [58, 389, 481, 415]},
  "fig-1": {"page": 4, "bbox": [62, 675, 478, 868], "caption": "图 1  溶解模式分区"}
}
```

用 PDF 提取器验证任意一段中文可以提取，并检查页对象中的字体与图像。渲染器会检查中文文字层、指定字体嵌入和素材数量，但不能验证译义和裁剪边界。用 `pdftoppm -r 150 -png translated.pdf preview` 渲染全部页面，逐页查版面；放大含化学反应箭头、上下标、长单位、细线与小图例的页面。对照原 PDF 确认图表编号、公式与图注位置、裁剪和多子图完整性。打印清晰度以最终纸面字号、原图有效像素和局部放大效果为准。
