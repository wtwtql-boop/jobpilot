"""
Part 4: 简历优化模块 PPT 生成脚本

仿照 Part 3 样式生成简历优化模块的演示文稿

使用方式:
    python generate_ppt_part4.py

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
PRIMARY_BLUE = RGBColor(0x1E, 0x40, 0xAF)  # 深蓝 - 主色
ACCENT_GREEN = RGBColor(0x10, 0xB9, 0x81)  # 翠绿
ACCENT_ORANGE = RGBColor(0xF5, 0x9E, 0x0B)  # 琥珀
ACCENT_PURPLE = RGBColor(0x8B, 0x5C, 0xF6)  # 紫色
ACCENT_PINK = RGBColor(0xEC, 0x48, 0x99)  # 粉色
TEXT_DARK = RGBColor(0x1F, 0x29, 0x37)  # 深色文字
TEXT_GRAY = RGBColor(0x6B, 0x72, 0x80)  # 灰色文字
BG_LIGHT = RGBColor(0xF3, 0xF4, 0xF6)  # 浅灰背景
BG_GREEN = RGBColor(0xD1, 0xFA, 0xE5)  # 浅绿背景
BG_ORANGE = RGBColor(0xFF, 0xFB, 0xEB)  # 浅橙背景
BG_BLUE = RGBColor(0xDB, 0xEA, 0xFE)  # 浅蓝背景
BG_PURPLE = RGBColor(0xF3, 0xE8, 0xFF)  # 浅紫背景


def add_flow_slide(prs):
    """第1页: 运行流程结构图 (仿照Part 3第1页)"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.3), Inches(12.5), Inches(0.8))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Part 4 完整项目规划：简历优化流程结构图"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 副标题
    sub_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.9), Inches(12.5), Inches(0.4))
    tf = sub_box.text_frame
    p = tf.paragraphs[0]
    p.text = "规划目标：根据 Part 3 的推荐结果，对简历进行定向优化，生成多风格版本，提升岗位匹配度。"
    p.font.size = Pt(12)
    p.font.color.rgb = TEXT_GRAY

    # ===== 上游输入区域 =====
    input_title = slide.shapes.add_textbox(Inches(0.4), Inches(1.4), Inches(2), Inches(0.4))
    tf = input_title.text_frame
    p = tf.paragraphs[0]
    p.text = "上游输入"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_BLUE

    # 结构化推荐结果框
    input_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.4), Inches(1.9), Inches(2.6), Inches(2.2))
    input_box.fill.solid()
    input_box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    input_box.line.color.rgb = PRIMARY_BLUE
    input_box.line.width = Pt(1.5)

    input_content = slide.shapes.add_textbox(Inches(0.5), Inches(2.0), Inches(2.4), Inches(2.0))
    tf = input_content.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "结构化推荐结果"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    items = [
        "• 目标岗位：后端开发实习生",
        "• 公司：CloudBridge / 杭州",
        "• 匹配分数：0.74",
        "• 匹配理由 / 不匹配原因",
        "• 简历修改重点"
    ]
    for item in items:
        p = tf.add_paragraph()
        p.text = item
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_GRAY
        p.space_before = Pt(4)

    # job_recommendations.json 标签
    json_tag = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(3.8), Inches(2.0), Inches(0.25))
    json_tag.fill.solid()
    json_tag.fill.fore_color.rgb = BG_BLUE
    json_tag.line.fill.background()
    tag_text = slide.shapes.add_textbox(Inches(0.5), Inches(3.8), Inches(2.0), Inches(0.25))
    tf = tag_text.text_frame
    p = tf.paragraphs[0]
    p.text = "job_recommendations.json"
    p.font.size = Pt(8)
    p.font.color.rgb = PRIMARY_BLUE
    p.alignment = PP_ALIGN.CENTER

    # ===== A. 岗位信息解析链 =====
    section_a = slide.shapes.add_textbox(Inches(3.3), Inches(1.4), Inches(3), Inches(0.4))
    tf = section_a.text_frame
    p = tf.paragraphs[0]
    p.text = "A. 目标岗位解析"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_BLUE

    # 步骤1: 推荐结果读取
    step1 = create_step_box(slide, Inches(3.3), Inches(1.9), "1", "推荐结果读取", "解析 job_recommendations.json\n提取目标岗位信息", PRIMARY_BLUE)

    # 步骤2: 岗位需求提取
    step2 = create_step_box(slide, Inches(5.0), Inches(1.9), "2", "岗位需求提取", "提取技能要求、经验\n薪资范围、工作地点", PRIMARY_BLUE)

    # 步骤3: 匹配度分析
    step3 = create_step_box(slide, Inches(6.7), Inches(1.9), "3", "匹配度分析", "分析当前简历与\n岗位要求的差距", ACCENT_GREEN)

    # 箭头
    add_arrow(slide, Inches(4.6), Inches(2.3), Inches(0.3), Inches(0.02))
    add_arrow(slide, Inches(6.3), Inches(2.3), Inches(0.3), Inches(0.02))

    # ===== B. 简历优化链 =====
    section_b = slide.shapes.add_textbox(Inches(3.3), Inches(3.3), Inches(3), Inches(0.4))
    tf = section_b.text_frame
    p = tf.paragraphs[0]
    p.text = "B. 简历优化链"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN

    # 步骤4: 简历解析
    step4 = create_step_box(slide, Inches(3.3), Inches(3.8), "4", "简历解析", "解析原始简历 HTML\n提取结构化数据", ACCENT_GREEN)

    # 步骤5: 风格选择
    step5 = create_step_box(slide, Inches(5.0), Inches(3.8), "5", "风格选择", "根据岗位类型选择\n优化风格模板", ACCENT_ORANGE)

    # 步骤6: 内容优化
    step6 = create_step_box(slide, Inches(6.7), Inches(3.8), "6", "内容优化", "LLM 增强项目描述\n技能重排、总结生成", ACCENT_PURPLE)

    # 步骤7: 匹配度重算
    step7 = create_step_box(slide, Inches(8.4), Inches(3.8), "7", "匹配度重算", "计算优化后匹配分\n对比优化前后", ACCENT_GREEN)

    # 步骤8: 多格式输出
    step8 = create_step_box(slide, Inches(10.1), Inches(3.8), "8", "多格式输出", "生成 HTML / Markdown\n变更记录、建议", PRIMARY_BLUE)

    # 箭头
    add_arrow(slide, Inches(4.6), Inches(4.2), Inches(0.3), Inches(0.02))
    add_arrow(slide, Inches(6.3), Inches(4.2), Inches(0.3), Inches(0.02))
    add_arrow(slide, Inches(8.0), Inches(4.2), Inches(0.3), Inches(0.02))
    add_arrow(slide, Inches(9.7), Inches(4.2), Inches(0.3), Inches(0.02))

    # ===== 候选岗位页面区域 =====
    resume_title = slide.shapes.add_textbox(Inches(0.4), Inches(4.6), Inches(2.6), Inches(0.4))
    tf = resume_title.text_frame
    p = tf.paragraphs[0]
    p.text = "原始简历"
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    resume_items = slide.shapes.add_textbox(Inches(0.4), Inches(5.0), Inches(2.6), Inches(1.2))
    tf = resume_items.text_frame
    tf.word_wrap = True
    items = ["• 简历 HTML / Markdown 格式", "• 教育背景、工作经历", "• 项目经验、技能列表", "• 由用户提供或模块3导入"]
    for i, item in enumerate(items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = item
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_GRAY
        p.space_before = Pt(3)

    # resume_profile.json 标签
    resume_tag = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(6.0), Inches(1.6), Inches(0.25))
    resume_tag.fill.solid()
    resume_tag.fill.fore_color.rgb = BG_BLUE
    resume_tag.line.fill.background()
    tag_text = slide.shapes.add_textbox(Inches(0.5), Inches(6.0), Inches(1.6), Inches(0.25))
    tf = tag_text.text_frame
    p = tf.paragraphs[0]
    p.text = "resume_profile.json"
    p.font.size = Pt(8)
    p.font.color.rgb = PRIMARY_BLUE
    p.alignment = PP_ALIGN.CENTER

    # ===== 流程标签 =====
    flow_tags = [
        ("optimization_result", Inches(3.3), Inches(5.3), BG_BLUE, PRIMARY_BLUE),
        ("style_selected", Inches(4.6), Inches(5.3), BG_ORANGE, ACCENT_ORANGE),
        ("enhanced_resume", Inches(5.9), Inches(5.3), BG_PURPLE, ACCENT_PURPLE),
        ("match_score_new", Inches(7.5), Inches(5.3), BG_GREEN, ACCENT_GREEN),
        ("final_output", Inches(9.2), Inches(5.3), RGBColor(0xFE, 0xE2, 0xE2), RGBColor(0xEF, 0x44, 0x44)),
    ]

    for text, left, top, bg_color, text_color in flow_tags:
        tag = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(1.2), Inches(0.28))
        tag.fill.solid()
        tag.fill.fore_color.rgb = bg_color
        tag.line.fill.background()
        tag_text = slide.shapes.add_textbox(left, top, Inches(1.2), Inches(0.28))
        tf = tag_text.text_frame
        p = tf.paragraphs[0]
        p.text = text
        p.font.size = Pt(8)
        p.font.color.rgb = text_color
        p.alignment = PP_ALIGN.CENTER

    # ===== 最终输出区域 =====
    output_title = slide.shapes.add_textbox(Inches(10.8), Inches(1.4), Inches(2.2), Inches(0.4))
    tf = output_title.text_frame
    p = tf.paragraphs[0]
    p.text = "最终输出"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_BLUE
    p.alignment = PP_ALIGN.RIGHT

    # 简历优化结果框
    result_box1 = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.3), Inches(1.9), Inches(2.7), Inches(1.6))
    result_box1.fill.solid()
    result_box1.fill.fore_color.rgb = BG_GREEN
    result_box1.line.fill.background()

    result1_title = slide.shapes.add_textbox(Inches(10.4), Inches(2.0), Inches(2.5), Inches(0.3))
    tf = result1_title.text_frame
    p = tf.paragraphs[0]
    p.text = "简历优化结果"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN

    result1_items = slide.shapes.add_textbox(Inches(10.4), Inches(2.35), Inches(2.5), Inches(1.1))
    tf = result1_items.text_frame
    tf.word_wrap = True
    items = ["• 优化后 HTML / Markdown 简历", "• 匹配分提升对比", "• matched_skills / missing_skills", "• optimization_changes.json"]
    for i, item in enumerate(items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = item
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_DARK
        p.space_before = Pt(3)

    # 可解释输出框
    result_box2 = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.3), Inches(3.7), Inches(2.7), Inches(1.4))
    result_box2.fill.solid()
    result_box2.fill.fore_color.rgb = BG_ORANGE
    result_box2.line.fill.background()

    result2_title = slide.shapes.add_textbox(Inches(10.4), Inches(3.8), Inches(2.5), Inches(0.3))
    tf = result2_title.text_frame
    p = tf.paragraphs[0]
    p.text = "可解释输出"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = ACCENT_ORANGE

    result2_items = slide.shapes.add_textbox(Inches(10.4), Inches(4.15), Inches(2.5), Inches(0.9))
    tf = result2_items.text_frame
    tf.word_wrap = True
    items = ["• 优化理由 (每项变更)", "• 技能调整说明", "• 改进建议列表", "• 风格适配说明"]
    for i, item in enumerate(items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = item
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_DARK
        p.space_before = Pt(3)

    # ===== 底部公式区域 =====
    formula_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.3), Inches(5.8), Inches(9.0), Inches(1.3))
    formula_box.fill.solid()
    formula_box.fill.fore_color.rgb = BG_ORANGE
    formula_box.line.fill.background()

    formula_title = slide.shapes.add_textbox(Inches(3.4), Inches(5.9), Inches(2), Inches(0.3))
    tf = formula_title.text_frame
    p = tf.paragraphs[0]
    p.text = "匹配度评分算法"
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = ACCENT_ORANGE

    formula_text = slide.shapes.add_textbox(Inches(3.4), Inches(6.2), Inches(8.5), Inches(0.5))
    tf = formula_text.text_frame
    p = tf.paragraphs[0]
    p.text = "match_score = (Σ(必需技能匹配 × 2) + Σ(优先技能匹配 × 1)) / 总分 × 100"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    formula_desc = slide.shapes.add_textbox(Inches(3.4), Inches(6.7), Inches(8.5), Inches(0.3))
    tf = formula_desc.text_frame
    p = tf.paragraphs[0]
    p.text = "必需技能权重 2x，优先技能权重 1x，计算百分比得分供用户直观了解匹配程度。"
    p.font.size = Pt(9)
    p.font.color.rgb = TEXT_GRAY

    return slide


def create_step_box(slide, left, top, num, title, desc, color):
    """创建流程步骤框"""
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(1.5), Inches(1.0))
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    box.line.color.rgb = color
    box.line.width = Pt(1.5)

    # 编号圆圈
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, left + Inches(0.05), top + Inches(0.05), Inches(0.25), Inches(0.25))
    circle.fill.solid()
    circle.fill.fore_color.rgb = color
    circle.line.fill.background()

    num_text = slide.shapes.add_textbox(left + Inches(0.05), top + Inches(0.05), Inches(0.25), Inches(0.25))
    tf = num_text.text_frame
    p = tf.paragraphs[0]
    p.text = num
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    p.alignment = PP_ALIGN.CENTER

    # 标题
    title_box = slide.shapes.add_textbox(left + Inches(0.05), top + Inches(0.35), Inches(1.4), Inches(0.25))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = color

    # 描述
    desc_box = slide.shapes.add_textbox(left + Inches(0.05), top + Inches(0.6), Inches(1.4), Inches(0.4))
    tf = desc_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = desc
    p.font.size = Pt(8)
    p.font.color.rgb = TEXT_GRAY

    return box


def add_arrow(slide, left, top, width, height):
    """添加箭头"""
    arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, left, top, width, height)
    arrow.fill.solid()
    arrow.fill.fore_color.rgb = TEXT_GRAY
    arrow.line.fill.background()


def add_detail_slide(prs):
    """第2页: 简历优化模块详细说明 (仿照Part 3第2页)"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.3), Inches(12.5), Inches(0.6))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "Part 4: 简历智能优化模块"
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 副标题
    sub_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.8), Inches(12.5), Inches(0.4))
    tf = sub_box.text_frame
    p = tf.paragraphs[0]
    p.text = "基于 LLM 的多风格简历优化系统，支持 5 种专业风格，实现岗位定向匹配"
    p.font.size = Pt(12)
    p.font.color.rgb = TEXT_GRAY

    # ===== 输入区域 =====
    input_title = slide.shapes.add_textbox(Inches(0.4), Inches(1.4), Inches(3), Inches(0.4))
    tf = input_title.text_frame
    p = tf.paragraphs[0]
    p.text = "输入：前置模块结果"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_BLUE

    # 推荐结果卡片
    rec_card = create_info_card(slide, Inches(0.4), Inches(1.9), "推荐结果", [
        "目标岗位：后端开发实习生",
        "公司：CloudBridge / 杭州 / 8k-12k",
        "匹配分：0.74",
        "修改重点：突出 FastAPI 经验"
    ], PRIMARY_BLUE)

    # 原始简历卡片
    resume_card = create_info_card(slide, Inches(0.4), Inches(3.8), "原始简历", [
        "教育：计算机本科 / 大三",
        "技能：Python, FastAPI, SQL",
        "项目：智能推荐系统",
        "缺失：Docker, Redis 经验"
    ], ACCENT_GREEN)

    # ===== 核心流程区域 =====
    flow_title = slide.shapes.add_textbox(Inches(4.0), Inches(1.4), Inches(6), Inches(0.4))
    tf = flow_title.text_frame
    p = tf.paragraphs[0]
    p.text = "核心流程：解析 → 风格选择 → LLM增强 → 匹配重算"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = PRIMARY_BLUE

    # 步骤框
    steps = [
        ("01", "简历解析", "resume text → structured data", Inches(4.0), Inches(1.9), PRIMARY_BLUE),
        ("02", "风格选择", "5种风格模板匹配", Inches(5.5), Inches(1.9), ACCENT_ORANGE),
        ("03", "LLM增强", "项目描述优化生成", Inches(7.0), Inches(1.9), ACCENT_PURPLE),
        ("04", "技能重排", "岗位相关技能前置", Inches(8.5), Inches(1.9), ACCENT_GREEN),
        ("05", "总结生成", "个人优势总结", Inches(4.0), Inches(3.2), PRIMARY_BLUE),
        ("06", "匹配重算", "优化后匹配度评分", Inches(5.5), Inches(3.2), ACCENT_GREEN),
        ("07", "多格式输出", "HTML / Markdown / JSON", Inches(7.0), Inches(3.2), ACCENT_ORANGE),
    ]

    for num, title, desc, left, top, color in steps:
        create_detail_step(slide, left, top, num, title, desc, color)

    # 箭头连接
    for i, (num, title, desc, left, top, color) in enumerate(steps[:-1]):
        if i < 3:  # 第一行
            add_arrow(slide, left + Inches(1.3), top + Inches(0.4), Inches(0.15), Inches(0.08))
        elif i == 3:  # 换行箭头
            pass
        else:  # 第二行
            add_arrow(slide, left + Inches(1.3), top + Inches(0.4), Inches(0.15), Inches(0.08))

    # ===== 综合评分区域 =====
    score_title = slide.shapes.add_textbox(Inches(4.0), Inches(4.5), Inches(4), Inches(0.4))
    tf = score_title.text_frame
    p = tf.paragraphs[0]
    p.text = "匹配度对比"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK
    p.alignment = PP_ALIGN.CENTER

    # 优化前分数
    score_before = create_score_circle(slide, Inches(4.3), Inches(5.0), "0.74", "优化前", ACCENT_ORANGE)
    # 优化后分数
    score_after = create_score_circle(slide, Inches(5.8), Inches(5.0), "0.89", "优化后", ACCENT_GREEN)
    # 提升
    score_boost = slide.shapes.add_textbox(Inches(5.15), Inches(5.3), Inches(0.8), Inches(0.4))
    tf = score_boost.text_frame
    p = tf.paragraphs[0]
    p.text = "↑15%"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN
    p.alignment = PP_ALIGN.CENTER

    # ===== 输出区域 =====
    output_title = slide.shapes.add_textbox(Inches(9.5), Inches(1.4), Inches(3), Inches(0.4))
    tf = output_title.text_frame
    p = tf.paragraphs[0]
    p.text = "输出：优化后简历"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN
    p.alignment = PP_ALIGN.RIGHT

    # 优化结果卡片
    result_card = create_info_card(slide, Inches(9.5), Inches(1.9), "优化结果", [
        "匹配分：0.74 → 0.89",
        "新增技能：Docker, Redis",
        "项目增强：量化指标添加",
        "风格：后端岗风"
    ], ACCENT_GREEN)

    # 变更记录卡片
    change_card = create_info_card(slide, Inches(9.5), Inches(3.8), "变更记录", [
        "技能重排：后端技能前置",
        "项目描述：STAR法则重构",
        "个人总结：新增优势总结",
        "optimization_changes.json"
    ], ACCENT_ORANGE)

    # ===== 五种风格说明 =====
    styles_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(4.0), Inches(5.8), Inches(5.3), Inches(1.4))
    styles_box.fill.solid()
    styles_box.fill.fore_color.rgb = BG_LIGHT
    styles_box.line.fill.background()

    styles_title = slide.shapes.add_textbox(Inches(4.1), Inches(5.9), Inches(2), Inches(0.3))
    tf = styles_title.text_frame
    p = tf.paragraphs[0]
    p.text = "五种优化风格"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    styles_text = slide.shapes.add_textbox(Inches(4.1), Inches(6.2), Inches(5.0), Inches(1.0))
    tf = styles_text.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "🏢 大厂风 | 🔬 科研风 | 📱 产品风 | 🧠 算法岗风 | ⚙️ 后端岗风"
    p.font.size = Pt(10)
    p.font.color.rgb = TEXT_DARK

    p = tf.add_paragraph()
    p.text = "每种风格针对不同岗位特点优化表达方式，突出相应优势"
    p.font.size = Pt(9)
    p.font.color.rgb = TEXT_GRAY
    p.space_before = Pt(6)

    # ===== 右侧说明 =====
    note_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.5), Inches(5.3), Inches(3.5), Inches(1.9))
    note_box.fill.solid()
    note_box.fill.fore_color.rgb = BG_GREEN
    note_box.line.fill.background()

    note_title = slide.shapes.add_textbox(Inches(9.6), Inches(5.4), Inches(3.3), Inches(0.3))
    tf = note_title.text_frame
    p = tf.paragraphs[0]
    p.text = "LLM 增强技术"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN

    note_text = slide.shapes.add_textbox(Inches(9.6), Inches(5.75), Inches(3.3), Inches(1.4))
    tf = note_text.text_frame
    tf.word_wrap = True
    items = [
        "• SFT: 监督微调学习专业表达",
        "• DPO: 直接偏好优化输出质量",
        "• 量化增强: STAR法则重构描述",
        "• 技能对齐: 自动匹配岗位需求"
    ]
    for i, item in enumerate(items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = item
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_DARK
        p.space_before = Pt(3)

    return slide


def create_info_card(slide, left, top, title, items, color):
    """创建信息卡片"""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(3.0), Inches(1.7))
    card.fill.solid()
    card.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    card.line.color.rgb = color
    card.line.width = Pt(1)

    title_box = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.1), Inches(2.8), Inches(0.3))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = color

    content_box = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.45), Inches(2.8), Inches(1.2))
    tf = content_box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = item
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_DARK
        p.space_before = Pt(3)

    return card


def create_detail_step(slide, left, top, num, title, desc, color):
    """创建详细步骤框"""
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(1.35), Inches(1.1))
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    box.line.color.rgb = color
    box.line.width = Pt(1.5)

    # 编号
    num_box = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.1), Inches(1.15), Inches(0.25))
    tf = num_box.text_frame
    p = tf.paragraphs[0]
    p.text = num
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = color

    # 标题
    title_box = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.4), Inches(1.15), Inches(0.25))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 描述
    desc_box = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.7), Inches(1.15), Inches(0.4))
    tf = desc_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = desc
    p.font.size = Pt(8)
    p.font.color.rgb = TEXT_GRAY

    return box


def create_score_circle(slide, left, top, score, label, color):
    """创建分数圆圈"""
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, left, top, Inches(1.0), Inches(1.0))
    circle.fill.solid()
    circle.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    circle.line.color.rgb = color
    circle.line.width = Pt(3)

    score_box = slide.shapes.add_textbox(left, top + Inches(0.25), Inches(1.0), Inches(0.4))
    tf = score_box.text_frame
    p = tf.paragraphs[0]
    p.text = score
    p.font.size = Pt(20)
    p.font.bold = True
    p.font.color.rgb = color
    p.alignment = PP_ALIGN.CENTER

    label_box = slide.shapes.add_textbox(left, top + Inches(0.65), Inches(1.0), Inches(0.3))
    tf = label_box.text_frame
    p = tf.paragraphs[0]
    p.text = label
    p.font.size = Pt(9)
    p.font.color.rgb = TEXT_GRAY
    p.alignment = PP_ALIGN.CENTER

    return circle


def add_comparison_slide(prs):
    """第3页: 优化效果对比展示 (仿照Part 3第3页)"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.3), Inches(12.5), Inches(0.6))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "简历优化效果对比展示"
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # ===== 左侧：优化前后对比 =====
    left_title = slide.shapes.add_textbox(Inches(0.4), Inches(1.0), Inches(5.5), Inches(0.4))
    tf = left_title.text_frame
    p = tf.paragraphs[0]
    p.text = "RESUME OPTIMIZATION"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = TEXT_GRAY

    left_main = slide.shapes.add_textbox(Inches(0.4), Inches(1.3), Inches(5.5), Inches(0.4))
    tf = left_main.text_frame
    p = tf.paragraphs[0]
    p.text = "简历优化对比"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 优化前卡片
    before_card = create_resume_card(slide, Inches(0.4), Inches(1.9), "优化前", "0.74", [
        ("电商平台开发", "负责前后端开发，使用 React 和 Node.js"),
        ("数据可视化系统", "开发了数据展示页面，优化了加载速度")
    ], [
        ("Python", ACCENT_GREEN),
        ("FastAPI", ACCENT_GREEN),
        ("SQL", ACCENT_GREEN)
    ], False)

    # 优化后卡片
    after_card = create_resume_card(slide, Inches(0.4), Inches(4.4), "优化后", "0.89", [
        ("电商平台架构重构", "• 设计并落地微服务架构拆分，将单体应用拆分为 50+ 独立服务\n• 引入 Kafka 消息队列，实现订单峰值 10万QPS 的稳定处理\n• 主导 Redis 集群优化，缓存命中率提升至 99.5%"),
        ("数据可视化系统", "• 基于 D3.js 开发实时数据大屏，支持 1000+ 数据点秒级渲染\n• 实现数据缓存策略，页面加载时间从 3s 降低至 500ms")
    ], [
        ("Python", ACCENT_GREEN),
        ("FastAPI", ACCENT_GREEN),
        ("SQL", ACCENT_GREEN),
        ("Docker", ACCENT_GREEN),
        ("Redis", ACCENT_GREEN),
        ("Kafka", ACCENT_GREEN)
    ], True)

    # ===== 中间分隔线 =====
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(6.2), Inches(1.0), Inches(0.02), Inches(6.0))
    line.fill.solid()
    line.fill.fore_color.rgb = RGBColor(0xE5, 0xE7, 0xEB)
    line.line.fill.background()

    # ===== 右侧：优化详情 =====
    right_title = slide.shapes.add_textbox(Inches(6.5), Inches(1.0), Inches(6.3), Inches(0.4))
    tf = right_title.text_frame
    p = tf.paragraphs[0]
    p.text = "OPTIMIZATION DETAILS"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = TEXT_GRAY

    right_main = slide.shapes.add_textbox(Inches(6.5), Inches(1.3), Inches(6.3), Inches(0.4))
    tf = right_main.text_frame
    p = tf.paragraphs[0]
    p.text = "优化详情分析"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 目标岗位卡片
    job_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.5), Inches(1.9), Inches(6.0), Inches(1.0))
    job_card.fill.solid()
    job_card.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    job_card.line.color.rgb = PRIMARY_BLUE
    job_card.line.width = Pt(1)

    job_title = slide.shapes.add_textbox(Inches(6.6), Inches(2.0), Inches(5.8), Inches(0.3))
    tf = job_title.text_frame
    p = tf.paragraphs[0]
    p.text = "目标岗位：后端开发实习生"
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    job_info = slide.shapes.add_textbox(Inches(6.6), Inches(2.35), Inches(5.8), Inches(0.5))
    tf = job_info.text_frame
    p = tf.paragraphs[0]
    p.text = "CloudBridge / 杭州 / 8k-12k / 实习"
    p.font.size = Pt(10)
    p.font.color.rgb = TEXT_GRAY

    # 匹配分数
    score_box = create_big_score(slide, Inches(10.5), Inches(1.9), "0.89", ACCENT_GREEN)

    # 优化说明卡片组
    reasons = [
        ("匹配理由", ACCENT_GREEN, BG_GREEN, [
            "• 简历中的 FastAPI 和 SQL 经验与岗位高度匹配",
            "• 项目描述重构后突出高并发处理能力",
            "• 新增 Docker 和 Redis 技能补齐缺口"
        ]),
        ("优化方法", ACCENT_ORANGE, BG_ORANGE, [
            "• 使用 STAR 法则重构项目描述",
            "• 添加量化指标（QPS、响应时间、命中率）",
            "• 技能列表按岗位需求重新排序"
        ]),
        ("改进建议", PRIMARY_BLUE, BG_BLUE, [
            "• 建议补充 Kubernetes 实践经验",
            "• 可增加云原生相关项目经历",
            "• 推荐参与开源项目贡献"
        ])
    ]

    y_pos = 3.1
    for title, title_color, bg_color, items in reasons:
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.5), Inches(y_pos), Inches(6.0), Inches(1.3))
        card.fill.solid()
        card.fill.fore_color.rgb = bg_color
        card.line.fill.background()

        card_title = slide.shapes.add_textbox(Inches(6.6), Inches(y_pos + 0.1), Inches(5.8), Inches(0.3))
        tf = card_title.text_frame
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = title_color

        card_content = slide.shapes.add_textbox(Inches(6.6), Inches(y_pos + 0.45), Inches(5.8), Inches(0.9))
        tf = card_content.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            if i == 0:
                p = tf.paragraphs[0]
            else:
                p = tf.add_paragraph()
            p.text = item
            p.font.size = Pt(9)
            p.font.color.rgb = TEXT_DARK
            p.space_before = Pt(3)

        y_pos += 1.4

    return slide


def create_resume_card(slide, left, top, label, score, projects, skills, is_optimized):
    """创建简历对比卡片"""
    height = Inches(2.3) if not is_optimized else Inches(3.0)

    if is_optimized:
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(5.6), height)
        card.fill.solid()
        card.fill.fore_color.rgb = BG_GREEN
        card.line.color.rgb = ACCENT_GREEN
        card.line.width = Pt(2)
    else:
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(5.6), height)
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        card.line.color.rgb = TEXT_GRAY
        card.line.width = Pt(1)

    # 标签
    label_bg = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left + Inches(0.2), top + Inches(0.15), Inches(0.8), Inches(0.35))
    label_bg.fill.solid()
    label_bg.fill.fore_color.rgb = PRIMARY_BLUE if not is_optimized else ACCENT_GREEN
    label_bg.line.fill.background()

    label_text = slide.shapes.add_textbox(left + Inches(0.2), top + Inches(0.18), Inches(0.8), Inches(0.3))
    tf = label_text.text_frame
    p = tf.paragraphs[0]
    p.text = label
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    p.alignment = PP_ALIGN.CENTER

    # 分数圆圈
    score_color = ACCENT_ORANGE if not is_optimized else ACCENT_GREEN
    score_circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, left + Inches(4.6), top + Inches(0.1), Inches(0.6), Inches(0.6))
    score_circle.fill.solid()
    score_circle.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    score_circle.line.color.rgb = score_color
    score_circle.line.width = Pt(3)

    score_text = slide.shapes.add_textbox(left + Inches(4.6), top + Inches(0.22), Inches(0.6), Inches(0.4))
    tf = score_text.text_frame
    p = tf.paragraphs[0]
    p.text = score
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = score_color
    p.alignment = PP_ALIGN.CENTER

    # 项目名称
    content_top = top + Inches(0.7)
    for project_name, project_desc in projects:
        proj_title = slide.shapes.add_textbox(left + Inches(0.2), content_top, Inches(5.2), Inches(0.25))
        tf = proj_title.text_frame
        p = tf.paragraphs[0]
        p.text = project_name
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = TEXT_DARK

        proj_desc = slide.shapes.add_textbox(left + Inches(0.2), content_top + Inches(0.25), Inches(5.2), Inches(0.8))
        tf = proj_desc.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = project_desc
        p.font.size = Pt(9)
        p.font.color.rgb = TEXT_GRAY

        content_top += Inches(0.9) if not is_optimized else Inches(1.2)

    # 技能标签
    skill_left = left + Inches(0.2)
    skill_top = content_top + Inches(0.1)
    for skill, color in skills:
        skill_tag = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, skill_left, skill_top, Inches(0.7), Inches(0.25))
        skill_tag.fill.solid()
        skill_tag.fill.fore_color.rgb = color
        skill_tag.line.fill.background()

        skill_text = slide.shapes.add_textbox(skill_left, skill_top, Inches(0.7), Inches(0.25))
        tf = skill_text.text_frame
        p = tf.paragraphs[0]
        p.text = skill
        p.font.size = Pt(8)
        p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        p.alignment = PP_ALIGN.CENTER

        skill_left += Inches(0.8)

    return card


def create_big_score(slide, left, top, score, color):
    """创建大分数显示"""
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, left, top, Inches(1.4), Inches(1.4))
    circle.fill.solid()
    circle.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    circle.line.color.rgb = color
    circle.line.width = Pt(4)

    score_text = slide.shapes.add_textbox(left, top + Inches(0.4), Inches(1.4), Inches(0.6))
    tf = score_text.text_frame
    p = tf.paragraphs[0]
    p.text = score
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = color
    p.alignment = PP_ALIGN.CENTER

    return circle


def add_architecture_slide(prs):
    """第4页: 系统架构图"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.3), Inches(12.5), Inches(0.6))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "简历优化模块系统架构"
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 架构框
    arch_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(1.2), Inches(12.3), Inches(5.8))
    arch_box.fill.solid()
    arch_box.fill.fore_color.rgb = BG_LIGHT
    arch_box.line.fill.background()

    # 核心组件
    components = [
        ("ResumeOptimizer\n核心优化器", Inches(5.0), Inches(1.5), PRIMARY_BLUE, [
            "optimize() 主优化流程",
            "_calculate_match_score() 匹配计算",
            "5种风格处理器"
        ]),
        ("LLMEnhancer\nLLM增强模块", Inches(2.0), Inches(3.0), ACCENT_PURPLE, [
            "enhance_project_description()",
            "generate_summary()",
            "suggest_improvements()"
        ]),
        ("Style Handlers\n风格处理器", Inches(5.0), Inches(3.0), ACCENT_ORANGE, [
            "BigTech / Research / Product",
            "Algorithm / Backend",
            "风格模板与关键词"
        ]),
        ("Utils\n工具模块", Inches(8.0), Inches(3.0), ACCENT_GREEN, [
            "Parser: 简历解析",
            "Renderer: HTML/Markdown渲染",
            "Helpers: 辅助函数"
        ]),
        ("Views\n数据模型", Inches(5.0), Inches(4.8), PRIMARY_BLUE, [
            "ResumeData / JobRequirement",
            "OptimizationResult",
            "Pydantic v2 验证"
        ])
    ]

    for title, left, top, color, items in components:
        comp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(3.0), Inches(1.4))
        comp.fill.solid()
        comp.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        comp.line.color.rgb = color
        comp.line.width = Pt(2)

        comp_title = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.1), Inches(2.8), Inches(0.4))
        tf = comp_title.text_frame
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = color

        comp_items = slide.shapes.add_textbox(left + Inches(0.1), top + Inches(0.55), Inches(2.8), Inches(0.8))
        tf = comp_items.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            if i == 0:
                p = tf.paragraphs[0]
            else:
                p = tf.add_paragraph()
            p.text = item
            p.font.size = Pt(9)
            p.font.color.rgb = TEXT_DARK
            p.space_before = Pt(2)

    return slide


def add_features_slide(prs):
    """第5页: 核心特性"""
    slide_layout = prs.slide_layouts[6]
    slide = prs.slides.add_slide(slide_layout)

    # 页面标题
    title_box = slide.shapes.add_textbox(Inches(0.4), Inches(0.3), Inches(12.5), Inches(0.6))
    tf = title_box.text_frame
    p = tf.paragraphs[0]
    p.text = "核心特性与项目成果"
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = TEXT_DARK

    # 特性卡片
    features = [
        ("🎯", "定向岗位匹配", "根据目标岗位要求，智能提取关键技能和经验，计算匹配度并提供优化建议", PRIMARY_BLUE),
        ("🎨", "多风格优化", "支持大厂风、科研风、产品风、算法岗风、后端岗风五种专业风格", ACCENT_ORANGE),
        ("🧠", "LLM 增强", "基于 SFT/DPO 技术，使用 STAR 法则重构项目描述，自动添加量化指标", ACCENT_PURPLE),
        ("⚡", "实时预览", "支持 HTML/Markdown 多格式输出，左右对比视图，一键切换风格", ACCENT_GREEN),
        ("📊", "量化评估", "匹配度评分算法，优化前后对比，技能缺口分析，变更记录追踪", PRIMARY_BLUE),
        ("🔧", "工具集成", "Browser-Use 工具调用，支持简历解析、生成和 LLM 服务调用", ACCENT_ORANGE)
    ]

    positions = [
        (Inches(0.5), Inches(1.2)),
        (Inches(4.5), Inches(1.2)),
        (Inches(8.5), Inches(1.2)),
        (Inches(0.5), Inches(3.5)),
        (Inches(4.5), Inches(3.5)),
        (Inches(8.5), Inches(3.5))
    ]

    for (icon, title, desc, color), (left, top) in zip(features, positions):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(3.8), Inches(2.0))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        card.line.color.rgb = color
        card.line.width = Pt(1.5)

        icon_box = slide.shapes.add_textbox(left + Inches(0.2), top + Inches(0.2), Inches(0.5), Inches(0.5))
        tf = icon_box.text_frame
        p = tf.paragraphs[0]
        p.text = icon
        p.font.size = Pt(28)

        title_box = slide.shapes.add_textbox(left + Inches(0.2), top + Inches(0.8), Inches(3.4), Inches(0.4))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(14)
        p.font.bold = True
        p.font.color.rgb = color

        desc_box = slide.shapes.add_textbox(left + Inches(0.2), top + Inches(1.25), Inches(3.4), Inches(0.7))
        tf = desc_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = desc
        p.font.size = Pt(10)
        p.font.color.rgb = TEXT_GRAY

    # 底部统计
    stats_box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.5), Inches(5.8), Inches(12.3), Inches(1.3))
    stats_box.fill.solid()
    stats_box.fill.fore_color.rgb = BG_GREEN
    stats_box.line.fill.background()

    stats = [
        ("5", "优化风格"),
        ("40%+", "匹配度提升"),
        ("<10s", "优化耗时"),
        ("3", "输出格式")
    ]

    stat_width = Inches(3.0)
    for i, (num, label) in enumerate(stats):
        left = Inches(0.8) + i * stat_width

        num_box = slide.shapes.add_textbox(left, Inches(6.0), Inches(2.5), Inches(0.6))
        tf = num_box.text_frame
        p = tf.paragraphs[0]
        p.text = num
        p.font.size = Pt(28)
        p.font.bold = True
        p.font.color.rgb = ACCENT_GREEN
        p.alignment = PP_ALIGN.CENTER

        label_box = slide.shapes.add_textbox(left, Inches(6.6), Inches(2.5), Inches(0.4))
        tf = label_box.text_frame
        p = tf.paragraphs[0]
        p.text = label
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_DARK
        p.alignment = PP_ALIGN.CENTER

    return slide


# ==================== 生成PPT ====================

# 第1页: 运行流程结构图
add_flow_slide(prs)

# 第2页: 模块详细说明
add_detail_slide(prs)

# 第3页: 优化效果对比
add_comparison_slide(prs)

# 第4页: 系统架构
add_architecture_slide(prs)

# 第5页: 核心特性
add_features_slide(prs)

# 保存PPT
output_path = "4_简历优化模块.pptx"
prs.save(output_path)
print(f"PPT generated: {os.path.abspath(output_path)}")
print(f"Total slides: {len(prs.slides)}")
