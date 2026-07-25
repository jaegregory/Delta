---
project: Delta 智学伴
register: product
aesthetic_direction: organic / natural
color_strategy: restrained
design_system: existing Tailwind + Lucide primitives
design_variance: 6
motion_intensity: 2
visual_density: 5
---

## Design Read

把 Delta 智学伴做成一张可每天打开的学习导航页：沉静、亲近，重点是下一步学习，而不是通用 AI 工作台。

## Signature

Delta 的签名是「成长轨迹」：以松石绿的圆角路径与小芽图标提示下一步学习。它只用于品牌标识、当前学习入口和进度，不把装饰扩散到所有组件。

## Color（锁定）

| 角色 | OKLCH | Hex | 用途 |
| --- | --- | --- | --- |
| 背景 | oklch(0.985 0.008 165) | #F7FBF9 | 应用画布 |
| 表面 | oklch(1 0.004 165) | #FEFFFE | 卡片与表格 |
| 文字 | oklch(0.24 0.025 165) | #243A34 | 标题和正文 |
| 弱文字 | oklch(0.50 0.020 165) | #61756F | 说明与元数据 |
| 边框 | oklch(0.90 0.020 165) | #D9E6E1 | 分区边界 |
| 强调色 | oklch(0.62 0.120 165) | #168A6A | 主操作与进度 |
| 成功 | oklch(0.62 0.120 165) | #168A6A | 已掌握 |
| 警示 | oklch(0.72 0.130 82) | #C98A19 | 待复习 |
| 危险 | oklch(0.58 0.175 28) | #C94B35 | 删除与错误 |
| 信息 | oklch(0.58 0.090 230) | #28799A | 中性提示 |

正文 #243A34 在 #F7FBF9 上对比度大于 10:1；弱文字 #61756F 在背景上大于 4.5:1；强调色用于白字按钮时使用深色状态以保证 AA。

## Type（锁定）

| 角色 | 字体 | 用途 |
| --- | --- | --- |
| 标题 | Lora，中文回退为 Songti SC | 少量页面标题与品牌 Delta |
| 正文 | PingFang SC、Microsoft YaHei、sans-serif | 任务、表格与表单 |
| 数据 | Geist Mono、monospace | 进度数字与辅助数据 |

## Scales（锁定）

- spacing: 4、8、12、16、20、24、32、40、48、64px
- radius: 8、12、16、9999px
- motion: 150、300、500ms，`cubic-bezier(0.16, 1, 0.3, 1)`；仅用于侧栏收起与主按钮反馈；尊重 `prefers-reduced-motion`
- icon: Lucide，线宽 1.5 或 1.9

## Voice

语气平实、面向学生与家长。动作词固定为「开始学习」「继续学习」「查看进度」「管理学习者」。不使用平台、赋能、革命性等营销词。

Every screen must read as the same product if placed side by side.
