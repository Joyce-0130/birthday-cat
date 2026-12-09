# v2 素材

使用内置 imagegen 统一补充表情；未使用需要 API key 的 CLI。

- `atlas.png`：原版站立、思考、担心、生日、趴睡和走路图集。
- `expressions-v2.png`：以原图集中的中性猫猫为参考，生成同一画风的开心、震惊、闭眼、不耐烦四种表情。
- 程序不再加载上一版三张尺寸不同的原始表情。所有站立表情使用同一个显示尺寸与脚底位置；思考气泡、帽子向上延伸，趴睡保持低姿态。
- 开箱、小花、zzz 和像素气泡均为程序绘制的动画。

表情图集最终提示词：

> Use case: precise-object-edit. Asset: four expression frames for an existing desktop pixel cat. Make a transparent PNG 2 columns by 2 rows sprite sheet. Use the attached image as the exact cat. The four sprites are COPIES of the SAME standing body, SAME head outline, SAME proportions, SAME raised tail, SAME ears, SAME gray/white markings, SAME forehead stripes and cheek colors. Only change the facial expression (eyes and tiny mouth). Do not redraw the body differently, do not enlarge head, do not stretch. No flowers or symbols or accessories. No labels, no background, no shadows. Crisp large square pixels matching reference. Equal square cells with generous fully transparent gutters 10% on all sides, sprite sits baseline90% each cell, all four identical height and width. TOP LEFT: happily smiling, both eyes curved into cute upward ^ ^ arcs, a little smiling mouth. TOP RIGHT: surprised round dark eyes with teal irises and highlights, small open round mouth (not star eyes). BOTTOM LEFT: calm eyes fully closed as thin horizontal lines, neutral tiny mouth. BOTTOM RIGHT: annoyed half-lidded teal eyes, flat skeptical brows, tiny neutral mouth. Transparent background, opaque white fur. Reference identity must be retained exactly, matching the original compact kitten with huge gray head and little white body.

实际输出为 1315×1196 透明 PNG。所有用户原始附件均保留未改动。
