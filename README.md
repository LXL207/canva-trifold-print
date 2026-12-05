# Canva 三折页设计与印刷

一套用于制作 **可编辑 Canva 双面三折页** 的 Codex 技能。从参考图和实物折法出发，完成分层排版、折叠校样和印刷文件。适用于校园宣传、活动介绍和产品手册。

## 能做什么

- 根据参考图还原视觉风格，保留独立文字、背景、插画和 Logo。
- 计算卷折或 Z 折的栏宽、正反折距和安全区。
- 核对合拢时的封面和封底、翻开后的第一跨页及完整展开的阅读顺序。
- 检查双页 PDF 的成品尺寸、四边出血和可选的矢量压线标。

## 安装到 Codex

将仓库克隆到用户级技能目录。仓库根目录的 [SKILL.md](SKILL.md) 是技能入口。也可以克隆到项目的 `.agents/skills/canva-trifold-print`，供该项目使用。 [Codex 技能文档](https://developers.openai.com/codex/skills)

```sh
git clone https://github.com/LXL207/canva-trifold-print.git "$HOME/.agents/skills/canva-trifold-print"
```

在 Codex 中调用：

> 用 $canva-trifold-print，按我给的参考图、文案和 Logo 制作 A4 双面三折页，交付 Canva 可编辑设计、折叠校样和印刷 PDF。

直接导入 Canva 需要当前环境提供 Canva 导入能力。技能也支持交付分层 PPTX，供后续导入。

## 单独运行折位检查

几何计算使用 Python 3 标准库，默认按 A4 横向卷折、右栏封面、3 mm 折入余量计算。

```sh
python scripts/fold_spec.py
python scripts/fold_spec.py --fold z
```

PDF 检查使用 PyMuPDF。

```sh
python -m pip install pymupdf
python scripts/fold_spec.py --pdf "送印.pdf" --bleed 3 --check-fold-marks
python scripts/fold_spec.py --pdf "A4打样.pdf" --bleed 0
```

脚本输出 JSON，校验未通过时返回非零状态。矢量压线标检查覆盖预期折位对应的出血框外短线。折法、纸张厚度和出血以印厂模板为准。更多说明见 [分层导入与送印](references/production.md)。

## 许可证

[MIT](LICENSE)
