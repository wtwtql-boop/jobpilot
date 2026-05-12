"""
桥接脚本 - 从 jobpilot mock 数据生成优化后的 markdown 简历

将 jobpilot 前端 demo 的硬编码简历/岗位数据输入 ResumeOptimizer，
遍历 5 种优化风格，渲染为 markdown，并可选择性覆写 jobpilot 的 mock-data.js。

Usage:
    python -m browser_use.resume_optimizer.generate_optimized_md          # 仅打印 markdown
    python -m browser_use.resume_optimizer.generate_optimized_md --write  # 覆写 mock-data.js
    python -m browser_use.resume_optimizer.generate_optimized_md -w --target /path/to/mock-data.js
"""

import argparse
import asyncio
import re
import sys
from pathlib import Path

from .optimizer import ResumeOptimizer, OptimizationStyle
from .views import (
	ResumeData,
	JobRequirement,
	Education,
	Experience,
	Project,
)
from .utils.renderer import TemplateRenderer

# ============================================================================
# Hardcoded jobpilot mock data (mirrors assets/mock-data.js)
# ============================================================================

MOCK_RESUME_JSON: dict = {
	'basic': {
		'name': '林见深',
		'email': 'jianshen.lin@example.com',
		'phone': '138-0000-8888',
		'city': '上海 · 杨浦',
	},
	'skills': {
		'core': ['Python', 'PyTorch', 'Transformers', 'LLM', 'RAG'],
		'llm': ['LangChain', 'Qwen', 'Agent', 'ReAct', 'Tool Use', 'Prompt Engineering'],
		'infra': ['Docker', 'Kubernetes', 'Linux', 'Git', 'CI/CD', 'Redis'],
		'soft': ['技术文档撰写', '跨部门协作', '技术分享与 mentoring', '敏捷开发'],
	},
	'education': [
		{
			'school': '复旦大学',
			'degree': '硕士',
			'major': '计算机科学与技术',
			'time': '2021 - 2024',
		},
		{
			'school': '同济大学',
			'degree': '本科',
			'major': '软件工程',
			'time': '2017 - 2021',
		},
	],
	'work': [
		{
			'company': '字节跳动 AI Lab',
			'role': '算法工程师实习生',
			'time': '2023.06 - 2024.03',
			'points': [
				'参与大模型训练与推理优化工作，使用 PyTorch + DeepSpeed 实现分布式训练方案，将训练效率提升 40%',
				'开发基于 LangChain 的 RAG 智能问答系统，支持多轮对话与工具调用，日均处理 10 万+ 请求',
				'设计并实现 Agent 自主决策框架，集成 ReAct 推理模式，将复杂任务完成率从 65% 提升至 89%',
				'编写技术文档与最佳实践指南，组织团队技术分享会覆盖 50+ 人次',
			],
		},
		{
			'company': '商汤科技',
			'role': 'NLP 算法实习生',
			'time': '2022.07 - 2022.12',
			'points': [
				'负责多模态文档理解项目中的文本处理模块，基于 LayoutLM 实现文档结构分析引擎',
				'构建大规模中文语料库清洗与预处理流水线，处理 10TB+ 非结构化数据',
				'优化 BERT-base 下游任务微调策略，在 SQuAD 中文数据集上 F1 指标提升 3.2%',
			],
		},
	],
	'projects': [
		{
			'name': 'JobPilot',
			'desc': (
				'智能求职助手 —— 基于大模型的简历优化与岗位匹配系统。'
				'支持 5 种风格模板，集成 LLM 增强与自动渲染功能，'
				'通过语义匹配实现简历-岗位双向对齐，匹配准确率达 92%。'
			),
			'time': '2024.01 - 2024.04',
			'tags': ['Python', 'FastAPI', 'LangChain', 'LLM', 'Resume Parsing', 'Semantic Matching'],
		},
		{
			'name': '多模态文档问答系统',
			'desc': (
				'基于多模态大模型的文档理解与问答系统，'
				'支持 PDF、图片等多种格式输入，实现结构化信息提取与自然语言问答。'
				'引入视觉-语言对齐机制，文档关键字段抽取准确率 95%+。'
			),
			'time': '2023.09 - 2023.12',
			'tags': ['PyTorch', 'Transformers', 'OCR', 'Document Understanding', 'Multimodal', 'LayoutLM'],
		},
		{
			'name': 'Resume2JD 对齐模型',
			'desc': (
				'基于对比学习的简历-岗位匹配模型。使用 SimCSE 框架训练文本表示，'
				'通过数据增强构造正负样本对，在简历筛选场景中 Top-5 准确率达 92%。'
				'支持在线推理，单条匹配耗时 < 50ms。'
			),
			'time': '2023.03 - 2023.06',
			'tags': ['NLP', 'SimCSE', 'Contrastive Learning', 'Semantic Matching', 'BERT', 'ONNX'],
		},
	],
}

MOCK_JOBS: list[dict] = [
	{
		'title': '大模型应用算法工程师',
		'company': '字节跳动',
		'skills': ['LLM', 'RAG', 'LangChain', 'Python', 'PyTorch'],
		'city': '北京 · 望京',
		'salary': '35K - 60K · 15 薪',
		'tags': ['LLM', 'Agent', 'RAG'],
		'desc': '负责大模型应用层算法研发，包括 RAG 系统、Agent 框架、模型微调等方向。',
	},
]

# jobpilot JS key → OptimizationStyle
STYLE_MAP: dict[str, OptimizationStyle] = {
	'bigtech': OptimizationStyle.BIG_TECH,
	'research': OptimizationStyle.RESEARCH,
	'product': OptimizationStyle.PRODUCT,
	'algo': OptimizationStyle.ALGORITHM,
	'backend': OptimizationStyle.BACKEND,
}

# Default target path for mock-data.js
DEFAULT_TARGET = Path('/tmp/jobpilot_extract/jobpilot/assets/mock-data.js')

# ============================================================================
# Data mapping functions
# ============================================================================


def mock_resume_to_resume_data(mock: dict) -> ResumeData:
	"""将 jobpilot mockResumeJSON 转换为 ResumeData"""
	basic = mock['basic']
	skills_raw = mock['skills']
	edu_list = mock['education']
	work_list = mock['work']
	proj_list = mock['projects']

	# Flatten all skill categories into one list
	all_skills: list[str] = []
	for category in ('core', 'llm', 'infra', 'soft'):
		all_skills.extend(skills_raw.get(category, []))

	# Map education entries
	education: list[Education] = []
	for edu in edu_list:
		time_str = edu.get('time', '')
		start_date, end_date = _parse_time_range(time_str)
		education.append(Education(
			institution=edu['school'],
			degree=edu['degree'],
			field=edu.get('major', ''),
			start_date=start_date,
			end_date=end_date,
		))

	# Map work experience entries
	experience: list[Experience] = []
	for w in work_list:
		experience.append(Experience(
			company=w['company'],
			position=w['role'],
			duration=w.get('time', ''),
			description='\n'.join(w.get('points', [])),
		))

	# Map project entries
	projects: list[Project] = []
	for p in proj_list:
		projects.append(Project(
			name=p['name'],
			description=p.get('desc', ''),
			duration=p.get('time', ''),
			technologies=p.get('tags', []),
		))

	return ResumeData(
		name=basic['name'],
		email=basic.get('email', ''),
		phone=basic.get('phone', ''),
		location=basic.get('city', ''),
		skills=all_skills,
		education=education,
		experience=experience,
		projects=projects,
	)


def mock_job_to_job_requirement(mock: dict) -> JobRequirement:
	"""将 jobpilot mockJobs 条目转换为 JobRequirement"""
	return JobRequirement(
		title=mock['title'],
		company=mock['company'],
		required_skills=mock.get('skills', []),
		preferred_skills=['Qwen', 'Agent', 'ReAct', 'Tool Use', 'SFT'],
		location=mock.get('city', ''),
		salary_range=mock.get('salary', ''),
		min_years=3,
		max_years=5,
	)


def _parse_time_range(time_str: str) -> tuple[str | None, str | None]:
	"""解析 '2021 - 2024' 格式的时间范围"""
	if not time_str or ' - ' not in time_str:
		return time_str if time_str else None, None
	parts = time_str.split(' - ', 1)
	start = parts[0].strip() if parts[0].strip() else None
	end = parts[1].strip() if len(parts) > 1 and parts[1].strip() else None
	return start, end

# ============================================================================
# JS output formatting
# ============================================================================


def _escape_js_template(content: str) -> str:
	"""转义在 JS 模板字符串中需要特殊处理的字符"""
	# 顺序重要：先转义反斜杠，再转义反引号和 ${}
	content = content.replace('\\', '\\\\')
	content = content.replace('`', '\\`')
	content = content.replace('${', '\\${')
	return content


def format_as_section_replacement(key: str, markdown: str) -> str:
	"""将 markdown 格式化为 JS 模板字面量声明

	返回格式: const {key}MD = `...`;
	"""
	escaped = _escape_js_template(markdown)
	return f'const {key}MD = `{escaped}`;'


def format_all_replacements(results: dict[str, str]) -> str:
	"""格式化全部 5 个风格的 JS 输出"""
	sections: list[str] = []
	for key in ('bigtech', 'research', 'product', 'algo', 'backend'):
		md = results.get(key, '')
		sections.append(format_as_section_replacement(key, md))
	return '\n\n'.join(sections)



def write_to_mock_data(target: Path, results: dict[str, str]) -> bool:
	"""用生成的内容覆写 mock-data.js 中对应的 markdown 段

	对每个 style key，在文件中查找并替换:
	    const {key}MD = `...`;
	"""
	if not target.exists():
		print(f'[ERROR] 目标文件不存在: {target}')
		return False

	content = target.read_text(encoding='utf-8')

	replaced_count = 0
	for key, markdown in results.items():
		escaped_md = _escape_js_template(markdown)
		replacement = f'const {key}MD = `{escaped_md}`;'

		# Match JS template literal, handling escaped backticks
		pattern = (r'const\s+' + re.escape(key) + r'MD\s*=\s*`(?:[^`\\]|\\.)*`\s*;')

		if re.search(pattern, content, re.DOTALL):
			content = re.sub(pattern, replacement, content, count=1, flags=re.DOTALL)
			replaced_count += 1
			print(f'  [+] 已替换 {key}MD')
		else:
			print(f'  [!] 未找到 {key}MD 声明，跳过')

	if replaced_count > 0:
		target.write_text(content, encoding='utf-8')
		print(f'\n[DONE] 已写入 {target} ({len(content)} bytes, replaced {replaced_count}/5)')
		return True
	else:
		print('\n[WARN] 未替换任何变量，文件未写入')
		return False


async def run_optimizations(verbose: bool = False) -> dict[str, str]:
	resume = mock_resume_to_resume_data(MOCK_RESUME_JSON)
	job = mock_job_to_job_requirement(MOCK_JOBS[0])
	optimizer = ResumeOptimizer()
	renderer = TemplateRenderer()

	results: dict[str, str] = {}
	for js_key, style in STYLE_MAP.items():
		if verbose:
			print(f'[INFO] start optimizing {js_key} ({style.value}) ...')
		result = await optimizer.optimize(resume, job, style)
		optimized_dict = result.optimized_resume.to_dict()
		md = renderer.render_to_markdown(optimized_dict)
		results[js_key] = md
		if verbose:
			print(f'  match score: {result.match_score:.1f}%')
			print(f'  changes: {len(result.changes)}')
			print(f'  suggestions: {len(result.suggestions)}')

	return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description='从 jobpilot mock 数据生成优化后的简历 markdown',
	)
	parser.add_argument(
		'-w', '--write',
		action='store_true',
		help='覆写 mock-data.js 中的 markdown 声明',
	)
	parser.add_argument(
		'--target',
		type=Path,
		default=DEFAULT_TARGET,
		help=f'目标 mock-data.js 路径（默认: {DEFAULT_TARGET}）',
	)
	parser.add_argument(
		'--verbose', '-v',
		action='store_true',
		help='输出详细日志',
	)
	return parser.parse_args(argv)


async def main(argv: list[str] | None = None) -> None:
	args = parse_args(argv)

	if args.verbose:
		print(f'[INFO] 目标文件: {args.target}')
		print(f'[INFO] 写入模式: {"ON" if args.write else "OFF (dry-run)"}')
		print()

	print('Running 5 optimization styles ...')
	print()

	results = await run_optimizations(verbose=args.verbose)

	print()
	print('=' * 60)
	print()

	if args.write:
		success = write_to_mock_data(args.target, results)
		if not success:
			sys.exit(1)
	else:
		# Dry-run: 打印生成的 JS 声明
		js_output = format_all_replacements(results)
		print(js_output)

	print()
	print('[OK] Done.')


if __name__ == '__main__':
	asyncio.run(main())
