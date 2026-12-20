# 宣传设计工作室 · Canva × PhotoCraft

**canva-trifold-print v2.0.0** 是一个中文 Codex 技能。你可以只改一张照片、写一篇招募稿，也可以从同一个活动主题出发，设计原创吉祥物，制作海报，再交付双面三折页。沿用原技能名，旧版折位命令继续可用。

[从一个校园换书活动看文案与角色设定](examples/book-exchange.md) · [技能入口](SKILL.md) · [分层修图](references/photocraft.md) · [送印指南](references/production.md)

## 在 Codex 中使用

新安装可克隆到用户技能目录。已有同名技能时，先保留个人修改，只更新现有副本。

```sh
git clone https://github.com/LXL207/canva-trifold-print.git "$HOME/.agents/skills/canva-trifold-print"
```

在 Codex 中输入任一条即可开始。

| 场景 | 可以直接使用的请求 |
| --- | --- |
| [宣传稿与海报](references/campaign.md) | 用 $canva-trifold-print 把这份活动通知改成一段可转发的招募稿和一张竖版海报，报名时间按原件保留。 |
| [原创 IP](references/character.md) | 用 $canva-trifold-print 为校园书展设计一只纸燕吉祥物，给出正侧背三视图和三个动作，保留左翼折角。 |
| [P 图与调色](references/photocraft.md) | 用 $canva-trifold-print 修掉照片桌面上的灰点，降低高光，保持肤色。先给一张试色和分层 PSD。 |
| [Logo 白底](references/photocraft.md) | 用 $canva-trifold-print 只去掉标志外部白底，保留内部白字，导出透明 PNG 和带蒙版的 PSD。 |
| [三折页](references/trifold.md) | 用 $canva-trifold-print 按参考图制作可编辑 A4 双面卷折页，右栏封面，交付数字校样与送印 PDF。 |

宣传写作和角色设定由 Codex 完成。实际绘图依赖当前环境的绘图能力。直接制作 Canva 链接需要可用的 Canva 连接与相应权限，亦可交付分层 PPTX 供导入。PSD 里的调整层不能当作已验证的 Canva 可编辑对象。

## 可独立运行的工具

在仓库根目录执行。推荐 Python 3.10 或更高版本。仅用文案和设定流程时不需要安装图像软件。

| 工具 | 用途 | 可选依赖 |
| --- | --- | --- |
| [photocraft_bridge.py](scripts/photocraft_bridge.py) | 去白底、局部修复、批量调色、同画布图片分层合成 | [PhotoCraft CLI](https://github.com/storytold/photocraft/releases)，实测 0.24.6 |
| [asset_preflight.py](scripts/asset_preflight.py) | 按摆放尺寸计算有效 PPI，标出低于目标的图片 | PPTX 用 Pillow，PDF 用 PyMuPDF |
| [fold_preview.py](scripts/fold_preview.py) | 从双页 PDF 生成卷折的五个阅读状态 | PyMuPDF |
| [fold_spec.py](scripts/fold_spec.py) | 卷折、Z 折栏宽与镜像折位，核查裁切、出血、矢量压线标 | 几何计算只用标准库，检查 PDF 用 PyMuPDF |

### 本地 PhotoCraft

将可信的 photocraft-cli 加入 PATH，或设置 PHOTOCRAFT_CLI 指向可执行文件。也可将绝对路径以 UTF-8 单行存入用户目录下的 `.config/canva-trifold-print/photocraft-cli.txt`。命令示例中的文件名和坐标需换成自己的。

```sh
python scripts/photocraft_bridge.py doctor
python scripts/photocraft_bridge.py grade photo.jpg --contrast 5 --vibrance 8 --out grade-v1
python scripts/photocraft_bridge.py logo logo.png --seed 0 0 --protect 120 75 --out logo-v1
python scripts/photocraft_bridge.py heal photo.jpg --spot 240 120 12 --out retouch-v1
python scripts/photocraft_bridge.py stack bg.png --layer character.png --out art-v1
```

编辑命令只写入新目录。每份结果包含 source.psd、preview.png 和 recipe.json。请按原图检查边缘、颜色和局部修改。批量调色共用参数，复杂换景和角色生成需要适合的创作工具。

### 校样与画质

```sh
python -m pip install pymupdf Pillow
python scripts/fold_spec.py
python scripts/fold_spec.py --fold z
python scripts/fold_spec.py --pdf "送印.pdf" --bleed 3 --check-fold-marks
python scripts/fold_spec.py --pdf "A4打样.pdf" --bleed 0
python scripts/asset_preflight.py "设计.pptx" --target 300
python scripts/asset_preflight.py "送印.pdf" --target 300 --strict
python scripts/fold_preview.py "送印.pdf" --out "卷折校样.pdf"
```

默认 A4 横向卷折，外侧从左到右为 97、100、100 mm，右侧封面，内侧镜像。纸厚、出血和折距按印厂模板确认。校样只用于检查阅读顺序，量产前按成品尺寸实际试折。

### 验证

```sh
python -m unittest discover -s tests -v
```

测试用临时合成样本，覆盖折位、翻开顺序、图像裁切、保护点、调色、修复、图层与防覆盖。无对应依赖的测试会跳过。

## 许可证

本仓库使用 [MIT](LICENSE)。PhotoCraft、Canva 与其他依赖各自适用其许可或服务条款，仓库不附带这些软件和用户素材。
