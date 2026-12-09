# v3.1 素材

v3.1 最终提示词（内置工具）：

> Precise cleanup of this existing transparent 2-column 2-row pixel cat sprite sheet. Keep all four cats in EXACTLY the same position, size, shapes and eye/mouth locations as the input. Keep the happy, surprised, closed-eye, half-lidded expressions. Keep teal eyes and the existing upper-left white highlights unchanged. CHANGE ONLY THIS: remove ALL peach/orange blush patches from the cheeks on every one of the four faces. Replace those blush pixels with the underlying opaque white muzzle fur, or opaque gray fur if above the muzzle boundary, so there is no peach or pink anywhere on the face. Ear interiors must stay pink. This is a facial animation component sheet: the program will separately preserve the original cat's own fixed cheek patches. Do not add any blush, outlines around cheek regions, tears, whiskers or decorations. Do not change eyes, mouth, ears, body, spacing, grid layout, pose, stripe placement or proportions. No labels or text. Preserve genuine transparent background and opaque white cat fur. Output the same arrangement and framing as input, with clean square pixel art.

v3.1 使用内置 imagegen 将表情组件中的腮红移除，保存为 `assets/expressions-v3.1.png`。程序保留原 idle 素材腮红的固定像素遮罩，脸部组件不能覆盖它；其余耳朵、身体和等比缩放保持一致。旧 `expressions-v3.png` 不随本版打包。下方保留历史修正记录。

使用内置 imagegen 统一补充表情；未使用需要 API key 的 CLI。

- `atlas.png`：原版站立、思考、担心、生日、趴睡和走路图集。
- `expressions-v3.png`：在 v2 表情上修正高光方向，保留开心、震惊、闭眼、不耐烦四种表情。程序仅将生成素材中的脸部绘制到同一张 idle 底图，耳朵、额头、身体、尾巴不再随表情切换而变化。
- 每种姿势都保持原始宽高比，以猫头宽度为共同大小参考；帽子、思考气泡和蛋糕不会被纳入身体比例。实体边界使用 alpha 阈值识别，避免透明杂点改变脚底位置。
- 开箱、小花、zzz、像素气泡、喂食小碗与食物动画均由 Qt 绘制。不含饱食度、好感度等数值。

v2 历史参考素材提示词（该图集不随 v3 打包）：

> Use case: precise-object-edit. Asset: four expression frames for an existing desktop pixel cat. Make a transparent PNG 2 columns by 2 rows sprite sheet. Use the attached image as the exact cat. The four sprites are COPIES of the SAME standing body, SAME head outline, SAME proportions, SAME raised tail, SAME ears, SAME gray/white markings, SAME forehead stripes and cheek colors. Only change the facial expression (eyes and tiny mouth). Do not redraw the body differently, do not enlarge head, do not stretch. No flowers or symbols or accessories. No labels, no background, no shadows. Crisp large square pixels matching reference. Equal square cells with generous fully transparent gutters 10% on all sides, sprite sits baseline90% each cell, all four identical height and width. TOP LEFT: happily smiling, both eyes curved into cute upward ^ ^ arcs, a little smiling mouth. TOP RIGHT: surprised round dark eyes with teal irises and highlights, small open round mouth (not star eyes). BOTTOM LEFT: calm eyes fully closed as thin horizontal lines, neutral tiny mouth. BOTTOM RIGHT: annoyed half-lidded teal eyes, flat skeptical brows, tiny neutral mouth. Transparent background, opaque white fur. Reference identity must be retained exactly, matching the original compact kitten with huge gray head and little white body.

v3 输出同样为 1315×1196 透明 PNG，使用内置 imagegen 修正。所有用户原始附件均保留未改动。

v3 最终提示词：

> Edit the attached transparent 2x2 pixel-art sprite sheet for a desktop cat companion. This is a precise corrective edit, not a redesign. Preserve the exact overall 2-column 2-row arrangement, gray and white palette, tiny peach blush, dark reddish brown pixel outline, teal pupils, neutral 3/4 standing pose and upward tail. Every cell MUST be an exact duplicate of the same body, head, upright ears, forehead stripes, paws and tail, with only eye and mouth pixels changing. Lock both ear silhouettes and peaks to the TOP LEFT cat's ears in all four cells; neither ear bends, tilts or changes height across expressions. The entire head and body must have identical width/height and identical baseline in each cell. Avoid rounded gradients: crisp square pixel edges.
> Top left: truly happy closed smiling upturned ^ ^ eyes, tiny cheerful w mouth.
> Top right: pleasantly surprised wide open round eyes, small o mouth. Every open eye's white highlight is at the UPPER LEFT of its pupil.
> Bottom left: peaceful blink, horizontal closed eyes and neutral mouth.
> Bottom right: unmistakably unimpressed half-lidded eyes, straight flattened upper eyelids at matching heights, subtle tiny flat mouth, not happy or angry. BOTH eyes have the same white highlight direction: a tiny square at the UPPER LEFT under the lid, teal only toward bottom. The highlight in the right-hand eye must NOT appear on its upper right.
> The four frames must align perfectly with consistent anatomy, not stretched or squashed. No ear motion, no alternate head angle, no extra paws, no lettering, no captions or grids. Keep genuine transparent alpha background.
