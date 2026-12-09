# 素材记录

图集使用内置 imagegen 工具生成，参考图为用户提供的中性猫猫图。没有调用需要 API key 的 CLI。

生成提示词：

> Use case: identity-preserve. Asset type: production desktop-pet sprite atlas. Use attached pixel cat as reference and preserve its exact gray/white pattern, pink ears, peach blush, dark brown chunky pixel outline, huge head, little body, three forehead stripes and raised tail. Create ONE transparent PNG sprite atlas in an exact 4 columns x 2 rows equal-cell grid, 1536x768 if possible. No text labels, no lines, no background, no floor, no shadows, absolutely no checkerboard baked in. Each cat completely contained within its cell with 8% padding, baseline at 90% cell height, visually consistent head size and same pixel grid. Top row left to right: 1 neutral original standing cat with normal teal eyes, 2 same cat wearing round gold glasses with a small three-dot thinking cloud above, 3 worried cat with raised inner eyebrows, 4 birthday cat wearing orange/yellow party hat with a little cake at its front feet. Bottom row left to right: 1 same cat lying flat on belly with forepaws stretched forward and eyes closed, low silhouette, tail tucked, no Z letters; 2 walk cycle pose A facing LEFT with original face and left feet forward; 3 walk cycle pose B facing LEFT with feet together under body; 4 walk cycle pose C facing LEFT with opposite feet forward. Walking poses must use exact same proportions and silhouette and visibly different leg positions, usable consecutively. Preserve white fur fully opaque, only outside silhouette transparent. Keep crisp square pixel art, no smoothing, no gradients. All eight assets separated with clear transparent gutters.

实际生成尺寸 1774 × 887，保留原始 alpha 通道。程序按人工检查后的区域读取精灵；绘制时使用最近邻缩放，保留像素边缘。闭眼、星星眼和不耐烦状态使用用户原图，生成姿势与手绘表情存在少量比例差异。
