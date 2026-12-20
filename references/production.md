# 分层导入与送印

## Canva 导入和核验

- 能在 Canva 中直接排版时，使用独立文本框、图像和形状。需要忠实还原参考图时，也可以先生成等比两页的 PPTX，从设计导入能力导入 Canva。按当前连接器的 live schema 选取支持本地设计文件的导入入口或使用 Canva 的文件导入界面。PPTX 本身是 ZIP 容器，通用媒体上传识别成 ZIP 时，转用设计文件导入。保持原版为可回退文件。
- 阅读导入后的页面尺寸、缩略图和实际元素结构。逐面检查 CJK 标题、罕见字、手动换行、字体映射、裁切和透明度，尤其是短字孤行。可编辑性以独立文字与图片元素为准。画面相似度以渲染结果为准。
- 若当前会话的 Canva 导入不可用，提供可导入的双页分层 PPTX、每面无字背景、独立插画和 Logo、精确文案与版式说明。明确哪些内容已实测，哪些仅可后续导入。

## 送印文件

- A4 打样版采用所需成品尺寸，无压线和裁切标。A4 横向本机打印可从实际大小、短边翻转开始，用一张纸双面实测正反朝向与折入。
- 印厂版根据印厂要求设置。3 mm 出血时，成品为 297 × 210 mm，BleedBox 为 303 × 216 mm。需要印厂标记时可为印刷标记留白，用更大的 MediaBox 容纳裁切标和压线标。使背景连续延伸到 BleedBox，标记全在出血框外，折位从 TrimBox 左缘计量。标记位置、纸张厚度和色彩配置以印厂要求为准。
- 对插画按实际放置毫米数计算有效 ppi。交付尺寸和原生像素分别记录，重采样不增加原图细节。高质量的文字尽可能保留为 PDF 可搜索文本或为印刷保留矢量字形。检查最后导出的 PDF，避免导出器意外降采样。
- 用 [折位计算脚本](../scripts/fold_spec.py) 核对对称折距和 PDF 边界。需要程序校验外部压线标时，使用脚本的标记检查。它适用于裁切框外的垂直矢量短线，具体样式和印厂规范仍以视觉校样为准。

## 命令示例

只生成 A4 卷折尺寸：

    python scripts/fold_spec.py --fold roll --width 297 --height 210 --allowance 3

校验两页送印文件（PDF 检查需要 PyMuPDF）：

    python scripts/fold_spec.py --bleed 3 --pdf "送印.pdf" --check-fold-marks

按成品尺寸检查不带出血的打样文件：

    python scripts/fold_spec.py --bleed 0 --pdf "A4打样.pdf"

## 画质核查和卷折校样

    python scripts/asset_preflight.py 设计.pptx --target 300
    python scripts/asset_preflight.py 送印.pdf --target 300 --strict
    python scripts/fold_preview.py 送印.pdf --cover right --allowance 3 --out 数字校样.pdf

- [清晰度脚本](../scripts/asset_preflight.py) 按图片像素与实际印刷英寸计算较低方向的有效 PPI，保留一位小数。目标按印厂要求设置。先查源文件再查最终 PDF。优先修正大幅不足且承载关键信息的图，轻微舍入差异结合原图判断。更换高分辨率素材或缩小摆放尺寸后复查。
- PPTX 需要 Pillow，读取常规顶层嵌入图片并考虑源裁切。组合、部分矢量和外链图片记入 skipped，母版、背景填充和形状填充不在计数内。PDF 使用 PyMuPDF，按绘制实例计数，含可能的遮罩、重复或被裁掉的内容。边长均不超过 2 像素的图块单列 tiny_tiles，不计入低清插图。默认只报告，--strict 在低于目标、存在跳过项或无可测图片时返回 1。报告不证明内容真有足够细节。
- [卷折校样脚本](../scripts/fold_preview.py) 使用 PyMuPDF，从两页 PDF 的 TrimBox 依次呈现封面、封底、翻开封面、内侧、外侧。输入顺序是外侧和内侧，页面应无旋转。左封面用 --cover left。保留折入余量露出的中栏窄边。该文件用于视觉复核，内含原 PDF 资源，不作脱敏裁剪或送印使用。Z 折用 fold_spec.py --fold z 计算，按实物面序另行校样。
