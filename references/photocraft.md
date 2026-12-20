# PhotoCraft 局部修图和分层制作

使用已授权的本地素材，先看原图、确定画布、色彩空间和用户要求保留的部分。以副本开始。命令从技能根目录运行。通过 PATH、环境变量 PHOTOCRAFT_CLI 或脚本的全局参数 --cli 指定可信的 photocraft-cli 可执行文件。首测使用 0.24.6。脚本不联网、不安装软件。若没有 CLI，保留其他流程，按环境使用可用的图像工具并说明实际交付格式。

    python scripts/photocraft_bridge.py doctor
    python scripts/photocraft_bridge.py info input.png

doctor 只检查版本与命令名。以下操作接受单层 8 位 RGB 或 RGBA 的 PNG、JPEG。避免直接处理相机 RAW、CMYK、16 位和需要保留专色或特殊色彩配置的文件。先校对方向，像素坐标原点在左上。指定全新的输出目录，产出 source.psd、preview.png 和 recipe.json。PSD 重新打开后才生成扁平预览。检查 PSD 图层、最终渲染和原图差异，发布前另行检查隐私元数据。

## 去 Logo 外白底

    python scripts/photocraft_bridge.py logo mark.png --seed 0 0 --tolerance 8 --protect 120 75 --out mark-v2

示例坐标须替换。种子取外沿不透明白色像素。用可重复的 --protect 指定内部白字、徽章及边界等需保留的实色像素。连通选区转成可逆蒙版。检查透明区是否误穿进内部、多个孤立角落、浅色边缘和内部白字。压缩白底有残点时，逐步提高容差并检查细线。厚实轮廓仍有浅边时可另存一版加 --tighten，将背景选区外扩 1 px、羽化 0.5 px。此选项会收窄主体边缘，细小标识慎用。保护点只反映抽样，不能代替全图检查。底色不均、主体与白底连通或原件已有透明通道时，优先复用透明原件或手动精修蒙版。不得用全局替换白色的方式处理。

## 批量调色

    python scripts/photocraft_bridge.py grade a.jpg b.png --brightness 3 --contrast 6 --vibrance 9 --temperature 4 --out series-v1

先以有代表性的一张试色。观察中性灰、肤色、品牌色、暗部和高光，确定修改目标。亮度与对比度一层，自然饱和度、饱和度、色温和色调一层。另可用 --saturation 和 --tint。数值为工具参数，温度并非开尔文。多张输入按顺序放入 001、002 等子目录。统一参数适合同光源组，混合光源先分组。对比预览后再决定是否扩展到整批。保护标志和指定颜色时先分离这些图层。

## 局部修图

    python scripts/photocraft_bridge.py heal photo.jpg --spot 240 120 12 --out retouch-v1

每个 --spot 指定圆心 X、Y 与直径，可多次给出。工具在复制层做污点修复，适合孤立小杂点。放大检查纹理重复、接缝和周边文字，叠加比对未指定区域。复杂换景、大物体移除、发丝蒙版或人物重绘需要更精细的选区与合适的图像编辑工具，不用大笔刷一次涂掉。保留原件与编辑范围记录。

## 分层合成

    python scripts/photocraft_bridge.py stack background.png --layer subject.png --layer foreground.png --out artwork-v1

输入已对齐的同画布素材，附加图层用透明 PNG，按从底到顶顺序放置。以文件名作为层名，重开后检查可见性与对齐。此模式组装像素图层。需要可编辑文字时，标题和正文留给排版工具，独立素材分别导入。不能从一张合并预览中自动还原原始层。
