# 📁 测试文件集（samples/）

这里放置用于测试 JobPilot 各模块的**示例简历文件**。

> ⚠️ 注意：当前 Demo 使用硬编码 Mock 解析，实际上传任何文件都会返回同一份**算法工程师（林见深）**的结构化结果。这些文件主要用于：
> 1. 在「上传简历」页演示拖拽/点击上传 UI
> 2. 展示 JobPilot 未来接入真实 LLM Parser 时的输入样例
> 3. 测试文件校验（扩展名白名单 / 大小限制）

## 📝 文件清单

| 文件 | 格式 | 大小 | 用途 |
|------|------|------|------|
| `测试简历_林见深.md` | Markdown | ~2 KB | ✅ **推荐优先使用**，正好对应 Demo 内置的解析结果 |
| `测试简历_林见深.txt` | 纯文本 | ~1.5 KB | 测试 TXT 解析；模拟传统简历导出场景 |
| `测试简历_林见深.json` | JSON | ~2.5 KB | 结构化数据样例，对应 LLM Parser 理想输出 |
| `测试简历_林见深.html` | HTML | ~5 KB | 美观的在线简历，测试 HTML 文件上传 |
| `测试简历_苏韵清_产品.md` | Markdown | ~1.5 KB | 第二角色（产品经理）简历，用于展示解析器对**不同岗位类型**的处理 |

## 🎬 测试步骤

1. 双击打开 `Project/index.html`
2. 进入「上传简历」页
3. **方式一（推荐）**：点击「载入候选人简历（示例）」按钮 → 直接使用内置示例
4. **方式二**：拖拽 `samples/` 下任一文件到上传区域 → 点击「开始解析」
5. 观察中间区的流式解析动画，以及右侧简历预览面板的结构化输出

## 🧪 支持的文件类型

前端校验白名单见 [`../assets/app.js`](../assets/app.js) 中的 `validateExt` 函数：

```
.pdf  .doc  .docx  .md  .txt  .html
```

超出此白名单的文件会触发 Toast 提示："仅支持 PDF / Word / Markdown / TXT / HTML"。

## 🔧 接入真实 Parser 后

当 `api.js` 中 `IS_MOCK = false`，并且后端已实现 `/parse_resume` 时：

- PDF 文件：建议走 `pdfplumber` / `PyMuPDF` + LLM 多阶段解析
- Word 文档：`python-docx` 读取后走 LLM
- Markdown / TXT / HTML：直接交给 LLM 做结构化抽取即可

解析输出的 JSON 结构请严格对齐 [`测试简历_林见深.json`](./测试简历_林见深.json) 的 Schema（basic / expect / education / work / projects / skills / honors）。
