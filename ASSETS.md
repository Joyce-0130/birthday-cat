# v4 素材与渲染

- `atlas.png`：站立、思考、担心、生日、趴睡和走路图集，沿用已有版本。
- `expressions-v4.png`：使用内置 imagegen 编辑原 v3 四表情图集，恢复完整桃色腮红，保留开心、惊讶、闭眼、无语。没有调用需要 API key 的 CLI。
- 程序现在读取覆盖整个脸颊的区域；不再把新脸挖出腮红色键孔洞拼回旧脸。去除切片边缘接触到的源头部外轮廓，保留底图的耳朵、身体和尾巴。两份图片均为灰色毛发的区域沿用底图，避免额头出现矩形色块。
- 每个姿势按原始宽高比缩放，头宽作为大小参考，帽子、蛋糕和思考气泡不计入身体大小。
- 蝴蝶结、星星发饰、生日帽、完成待办的星星与勾、开箱、像素气泡、小花、喂食、zzz 和烟花由 Qt 绘制。
- 旧表情图集和原始参考图片不随 v4 发行包重复分发；用户原始文件及旧版本均未更改。

v4 图像编辑提示词：

> Edit this exact 2x2 cat sprite sheet with transparent background. Keep exact cell layout, all four silhouettes, ears, bodies, scale, lighting, head dimensions, gray fur and white muzzle, brown outlines, and poses unchanged. Preserve the exact expressions: upper left smiling closed eyes, upper right surprised eyes, lower left eyes closed resting, lower right half-lidded unimpressed eyes. Eye highlights always upper-left within both eyes. IMPORTANT repair only cheeks/pixel alignment: in ALL FOUR frames show two COMPLETE generous peach blush patches under the eyes, same positions and full shapes in all four expressions. They must NOT disappear, get cropped, get sliced by a rectangle or grey band, or split into disconnected shards on closed-eye or half-lidded faces. Make each peach patch clean coherent aligned pixel-art stepped shape, matching the already appealing large round pixel blush in this reference. Keep gentle face shape and expression, no redesign, no gradients or inconsistent patch backgrounds, no extra objects, no text, no watermark. All outlines/facial features on coherent sharp pixel grid. Exact same 2 by 2 transparent sprite sheet composition as reference. Whole cats visible with padding.

生成图片后，另通过程序中的统一底图、脸部定位和等比缩放校正集成；验收以 Qt 实际渲染为准，而非仅看提示词。
