"""
简历优化模块 PPT 生成脚本

使用方式:
    python generate_ppt.py

将在当前目录生成 "4_简历优化模块.pptx"
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import os

# 创建演示文稿 (使用16:9宽屏)
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

# 定义颜色方案 (参考原PPT的配色)
PRIMARY_COLOR = RGBColor(0x1E, 0x40, 0xAF)  # 深蓝
ACCENT_PURPLE = RGBColor(0x8B, 0x5C, 0xF6)  # 紫色
ACCENT_PINK = RGBColor(0xEC, 0x48, 0x99)  # 粉色
ACCENT_EMERALD = RGBColor(0x10, 0xB9, 0x81)  # 翠绿
ACCENT_AMBER = RGBColor(0xF5, 0x9E, 0x0B)  # 琥珀
TEXT_DARK = RGBColor(0x1F, 0x29, 0x37)  # 深色文字
TEXT_GRAY = RGBColor(0x6B, 0x72, 0x80)  # 灰色文字


def add_title_slide(prs, title, subtitle):
    """添加标题页"""
    slide_layout = prs.slide_layouts[6]  # 空白布局
    slide = prs.slides.add_slide(slide_layout)

    # 添加渐变背景
    background = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height
    )
    background.fill.solid()
    background.fill.fore_color.rgb = PRIMARY_COLOR
    background.line.fill.background()

    # 标题
    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(2.5), Inches(12.333), Inches(1.5))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(54)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    p.alignment = PP_ALIGN.CENTER

    # 副标题
    sub_box = slide.shapes.add_textbox(Inches(0.5), Inches(4.2), Inches(12.333), Inches(1))
    tf = sub_box.text_frame
    p = tf.paragraphs[0]
    p.text = subtitle
    p.font.size = Pt(24)
    p.font.color.rgb = RGBColor(0xBF, 0xDB, 0xFE)
    p.alignment = PP_ALIGN.CENTER

    return slide


def add_section_slide(prs, number, title, subtitle):
    """添加章节页 (如 "4. 模块详解")"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 左侧色块
    left_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.3), prs.slide_height
    )
    left_bar.fill.solid()
    left_bar.fill.fore_color.rgb = PRIMARY_COLOR
    left_bar.line.fill.background()

    # 编号
    num_box = slide.shapes.add_textbox(Inches(1), Inches(2.8), Inches(2), Inches(1.5))
    tf = num_box.text_frame
    p = tf.paragraphs[0]
    p.text = number
    p.font.size = Pt(72)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_COLOR

    # 标题
    title_box = slide.shapes.add_textbox(Inches(3.5), Inches(3), Inches(8), Inches(1))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(44)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 副标题
    sub_box = slide.shapes.add_textbox(Inches(3.5), Inches(4), Inches(8), Inches(0.8))
    tf = sub_box.text_frame
    p = tf.paragraphs[0]
    p.text = subtitle
    p.font.size = Pt(20)
    p.font.color.rgb = TEXT_GRAY

    return slide


def add_content_slide(prs, title, content_items, extra_content=None):
    """添加内容页"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 顶部装饰条
    top_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.1)
    )
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = PRIMARY_COLOR
    top_bar.line.fill.background()

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.4), Inches(12.333), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 内容区域
    content_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.4), Inches(12.333), Inches(5.5))
    tf = content_box.text_frame
    tf.word_wrap = True

    for i, item in enumerate(content_items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()

        if isinstance(item, dict):
            p.text = item.get('text', '')
            p.level = item.get('level', 0)
            p.font.size = Pt(item.get('size', 18))
            p.font.color.rgb = item.get('color', TEXT_DARK)
            p.font.bold = item.get('bold', False)
        else:
            p.text = item
            p.font.size = Pt(18)
            p.font.color.rgb = TEXT_DARK
            p.level = 0

    return slide


def add_two_column_slide(prs, title, left_title, left_content, right_title, right_content):
    """添加双栏内容页"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 顶部装饰条
    top_bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.1)
    )
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = PRIMARY_COLOR
    top_bar.line.fill.background()

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.5), Inches(0.4), Inches(12.333), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 左栏标题
    left_title_box = slide.shapes.add_textbox(Inches(0.5), Inches(1.4), Inches(5.8), Inches(0.6))
    tf = left_title_box.text_frame
    p = tf.paragraphs[0]
    p.text = left_title
    p.font.size = Pt(20)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_COLOR

    # 左栏内容
    left_box = slide.shapes.add_textbox(Inches(0.5), Inches(2.1), Inches(5.8), Inches(5))
    tf = left_box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(left_content):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = line
        p.font.size = Pt(14)
        p.font.color.rgb = TEXT_DARK

    # 分隔线
    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(6.5), Inches(1.4), Inches(0.02), Inches(5.5)
    )
    line.fill.solid()
    line.fill.fore_color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
    line.line.fill.background()

    # 右栏标题
    right_title_box = slide.shapes.add_textbox(Inches(6.8), Inches(1.4), Inches(5.8), Inches(0.6))
    tf = right_title_box.text_frame
    p = tf.paragraphs[0]
    p.text = right_title
    p.font.size = Pt(20)
    p.font.bold = True
    p.font.color.rgb = ACCENT_PURPLE

    # 右栏内容
    right_box = slide.shapes.add_textbox(Inches(6.8), Inches(2.1), Inches(5.8), Inches(5))
    tf = right_box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(right_content):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = line
        p.font.size = Pt(14)
        p.font.color.rgb = TEXT_DARK

    return slide


# ==================== 开始创建PPT内容 ====================

# 第1页: 章节标题页
add_section_slide(prs, "4", "简历优化模块", "RESUME OPTIMIZER")

# 第2页: 模块概述
add_content_slide(prs, "4. 简历优化模块 — 概述", [
    "ResumeOptimizer 是一个基于大语言模型（LLM）的智能简历优化系统",
    "",
    "🎯 核心目标：",
    "  • 根据目标岗位定向优化简历内容",
    "  • 支持多种专业风格（大厂风、科研风、产品风等）",
    "  • 提升简历与岗位的匹配度，增加面试机会",
    "",
    "💡 创新点：",
    "  • 结合 SFT / DPO / GRPO 等先进训练技术生成高质量内容",
    "  • 量化成果自动提取与增强",
    "  • 实时匹配度评分与改进建议",
])

# 第3页: 核心功能
add_content_slide(prs, "4. 简历优化模块 — 核心功能", [
    "🎯 定向岗位匹配",
    "  • 解析职位描述，提取关键技能和要求",
    "  • 智能计算简历与岗位的匹配分数",
    "",
    "🎨 多风格优化",
    "  • 大厂风：强调技术深度、系统设计、量化成果",
    "  • 科研风：突出论文专利、研究方法和学术贡献",
    "  • 产品风：展示用户思维、数据驱动决策能力",
    "  • 算法岗风：强调模型优化、竞赛成绩、数学基础",
    "  • 后端岗风：突出架构设计、高并发、云原生经验",
    "",
    "📊 量化增强",
    "  • 自动识别项目描述中的量化指标",
    "  • 使用 STAR 法则重构经历描述",
])

# 第4页: 系统架构
add_content_slide(prs, "4. 简历优化模块 — 系统架构", [
    "📐 模块化架构设计",
    "",
    "  ResumeOptimizer (核心优化器)",
    "    ├─ optimize() 主优化流程",
    "    ├─ _calculate_match_score() 匹配度计算",
    "    └─ 5种风格处理器 (BigTech/Research/Product/Algorithm/Backend)",
    "",
    "  LLMEnhancer (LLM增强模块)",
    "    ├─ enhance_project_description() 项目描述增强",
    "    ├─ generate_summary() 个人总结生成",
    "    └─ suggest_improvements() 改进建议",
    "",
    "  Views (数据模型)",
    "    ├─ ResumeData / JobRequirement / OptimizationResult",
    "    └─ Pydantic v2 数据验证与序列化",
])

# 第5页: 五种风格详解
add_content_slide(prs, "4. 简历优化模块 — 五种优化风格", [
    {"text": "🏢 大厂风 (Big Tech)", "bold": True, "color": PRIMARY_COLOR, "size": 20},
    "    强调技术深度和系统设计，量化成果（用户量、性能提升、营收等）",
    "",
    {"text": "🔬 科研风 (Research)", "bold": True, "color": ACCENT_PURPLE, "size": 20},
    "    突出论文、专利、研究成果，展示研究方法和实验设计",
    "",
    {"text": "📱 产品风 (Product)", "bold": True, "color": ACCENT_PINK, "size": 20},
    "    强调用户思维和产品sense，突出数据驱动决策",
    "",
    {"text": "🧠 算法岗风 (Algorithm)", "bold": True, "color": ACCENT_EMERALD, "size": 20},
    "    强调算法能力和模型优化，突出竞赛成绩和开源贡献",
    "",
    {"text": "⚙️ 后端岗风 (Backend)", "bold": True, "color": ACCENT_AMBER, "size": 20},
    "    强调系统设计和架构能力，突出高并发、高可用经验",
])

# 第6页: LLM技术
add_two_column_slide(
    prs,
    "4. 简历优化模块 — LLM增强技术",
    "🎓 SFT (监督微调)",
    [
        "Supervised Fine-Tuning",
        "",
        "• 基于高质量简历样本进行微调",
        "• 学习专业的表达方式",
        "• 掌握各行业的术语和关键词",
        "• 理解不同岗位的核心要求",
    ],
    "⚖️ DPO (直接偏好优化)",
    [
        "Direct Preference Optimization",
        "",
        "• 对比学习 HR 偏好的简历",
        "• 优化输出质量",
        "• 区分高质量与低质量描述",
        "• 使生成内容更符合招聘标准",
    ]
)

# 第7页: 优化流程
add_content_slide(prs, "4. 简历优化模块 — 优化流程", [
    "📋 五步优化流程",
    "",
    "  1️⃣  简历解析",
    "      解析 HTML/Markdown/PDF 简历，提取结构化数据（教育、经历、项目、技能）",
    "",
    "  2️⃣  岗位分析",
    "      提取职位描述中的技能要求、经验要求和关键词",
    "",
    "  3️⃣  匹配计算",
    "      计算当前匹配度，识别技能缺口和优化空间",
    "",
    "  4️⃣  风格优化",
    "      应用选定的风格模板，LLM 增强项目描述和个人总结",
    "",
    "  5️⃣  输出生成",
    "      生成优化后的 HTML/Markdown 简历和变更报告",
])

# 第8页: 代码示例 - 核心类
add_content_slide(prs, "4. 简历优化模块 — 核心代码示例", [
    "class ResumeOptimizer:",
    "    \"\"\"简历优化器 - 根据目标岗位需求，使用不同风格模板优化简历\"\"\"",
    "",
    "    def __init__(self, llm_service: LLMService | None = None):",
    "        self.llm_enhancer = LLMEnhancer(llm_service)",
    "        self.style_handlers = {",
    "            OptimizationStyle.BIG_TECH: self._apply_big_tech_style,",
    "            OptimizationStyle.RESEARCH: self._apply_research_style,",
    "            OptimizationStyle.PRODUCT: self._apply_product_style,",
    "            ...",
    "        }",
    "",
    "    async def optimize(",
    "        self, resume: ResumeData, job: JobRequirement,",
    "        style: OptimizationStyle = OptimizationStyle.BIG_TECH",
    "    ) -> OptimizationResult:",
    "        # 计算匹配度 → 应用风格优化 → 生成建议 → 返回结果",
])

# 第9页: 代码示例 - 匹配度计算
add_content_slide(prs, "4. 简历优化模块 — 匹配度计算算法", [
    "def _calculate_match_score(",
    "    self, resume: ResumeData, job: JobRequirement",
    ") -> float:",
    "    \"\"\"计算简历与岗位的匹配分数\"\"\"",
    "    score, total = 0.0, 0",
    "",
    "    # 必需技能匹配 (权重 2x)",
    "    for skill in job.required_skills:",
    "        total += 2",
    "        if any(skill.lower() in rs.lower() for rs in resume.skills):",
    "            score += 2",
    "",
    "    # 优先技能匹配 (权重 1x)",
    "    for skill in job.preferred_skills:",
    "        total += 1",
    "        if any(skill.lower() in rs.lower() for rs in resume.skills):",
    "            score += 1",
    "",
    "    return (score / total * 100) if total > 0 else 0.0",
])

# 第10页: HTML展示页面
add_content_slide(prs, "4. 简历优化模块 — HTML可视化展示", [
    "🌐 精美的 Web 展示界面",
    "",
    "  技术栈：",
    "    • Tailwind CSS - 现代化样式设计",
    "    • Font Awesome - 丰富的图标库",
    "    • Vanilla JS - 流畅的交互体验",
    "",
    "  功能特性：",
    "    • 左右对比视图 - 原始简历 vs 优化后",
    "    • 实时风格切换 - 一键查看5种风格效果",
    "    • 匹配度可视化 - 动态环形进度条展示",
    "    • 变更时间线 - 清晰展示每项优化变更",
    "",
    "  页面模块：",
    "    • Hero 区域 / 功能特性 / 五种风格卡片",
    "    • 实时演示区 / LLM技术介绍 / 优化流程图",
])

# 第11页: 效果对比 - 大厂风
add_two_column_slide(
    prs,
    "4. 简历优化模块 — 效果对比（大厂风）",
    "优化前",
    [
        "电商平台开发",
        "负责前后端开发，使用 React 和 Node.js",
        "",
        "数据可视化系统",
        "开发了数据展示页面，优化了加载速度",
        "",
        "匹配度: 45%",
    ],
    "优化后",
    [
        "电商平台架构重构",
        "• 设计并落地微服务架构拆分，将单体应用",
        "  拆分为 50+ 独立服务",
        "• 引入 Kafka 消息队列，实现订单峰值",
        "  10万QPS 的稳定处理",
        "• 主导 Redis 集群优化，缓存命中率提升至",
        "  99.5%，DB 负载降低 60%",
        "",
        "匹配度: 85% ✨",
    ]
)

# 第12页: 工具调用集成
add_content_slide(prs, "4. 简历优化模块 — 工具调用集成", [
    "🔧 Browser-Use 工具调用能力",
    "",
    "  简历解析工具",
    "    • 支持 HTML / Markdown / PDF 格式简历解析",
    "    • 自动提取结构化数据：教育、经历、项目、技能",
    "",
    "  简历生成工具",
    "    • generate_html_resume() - 生成精美 HTML 简历",
    "    • generate_markdown_resume() - 生成 Markdown 格式",
    "    • 支持一键导出和在线预览",
    "",
    "  LLM 服务调用",
    "    • 支持 OpenAI / Anthropic / Google 等多提供商",
    "    • 异步非阻塞调用，优化性能",
    "    • 自动重试和错误处理机制",
])

# 第13页: 项目成果
add_content_slide(prs, "4. 简历优化模块 — 项目成果", [
    "📊 核心指标",
    "",
    "  • 支持 5 种专业优化风格",
    "  • 简历-岗位匹配度平均提升 40%+",
    "  • 优化耗时 < 10 秒",
    "  • 支持 3 种输入/输出格式 (HTML/Markdown/Dict)",
    "",
    "✅ 实现功能",
    "",
    "  • 完整的简历数据模型 (Pydantic v2)",
    "  • 五种风格优化处理器",
    "  • LLM 增强模块 (项目描述/个人总结/改进建议)",
    "  • 精美的 HTML 可视化展示页面",
    "  • 完整的单元测试覆盖",
])

# 保存PPT
output_path = "4_简历优化模块.pptx"
prs.save(output_path)
print(f"PPT generated: {os.path.abspath(output_path)}")
print(f"Total slides: {len(prs.slides)}")
