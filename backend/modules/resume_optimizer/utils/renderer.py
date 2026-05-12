"""
模板渲染器

支持将优化后的简历渲染为不同格式：HTML、Markdown、PDF
"""

import re
from pathlib import Path
from typing import Any


class TemplateRenderer:
	"""简历模板渲染器"""

	def __init__(self, template_dir: str | None = None):
		if template_dir:
			self.template_dir = Path(template_dir)
		else:
			self.template_dir = Path(__file__).parent.parent / 'templates'

	def render_to_html(
		self,
		resume_data: dict[str, Any],
		style: str = 'modern',
		output_path: str | None = None
	) -> str:
		"""
		渲染为HTML

		Args:
			resume_data: 简历数据
			style: 模板风格 (modern, classic)
			output_path: 输出路径

		Returns:
			str: HTML内容
		"""
		# 读取模板文件
		template_file = self.template_dir / f'{style}.html'

		if template_file.exists():
			template = template_file.read_text(encoding='utf-8')
			html = self._render_template(template, resume_data)
		else:
			# 如果模板不存在，使用内置生成
			html = self._generate_html(resume_data, style)

		if output_path:
			Path(output_path).write_text(html, encoding='utf-8')

		return html

	def render_to_markdown(
		self,
		resume_data: dict[str, Any],
		output_path: str | None = None
	) -> str:
		"""
		渲染为Markdown

		Args:
			resume_data: 简历数据
			output_path: 输出路径

		Returns:
			str: Markdown内容
		"""
		md = self._generate_markdown(resume_data)

		if output_path:
			Path(output_path).write_text(md, encoding='utf-8')

		return md

	def render_to_pdf(
		self,
		resume_data: dict[str, Any],
		style: str = 'modern',
		output_path: str | None = None
	) -> bytes:
		"""
		渲染为PDF

		Args:
			resume_data: 简历数据
			style: 模板风格
			output_path: 输出路径

		Returns:
			bytes: PDF内容
		"""
		try:
			from weasyprint import HTML, CSS

			html = self.render_to_html(resume_data, style)

			# 添加打印样式
			css = '''
				@page { size: A4; margin: 1cm; }
				body { font-size: 10pt; }
			'''

			pdf = HTML(string=html).write_pdf(stylesheets=[CSS(string=css)])

			if output_path:
				Path(output_path).write_bytes(pdf)

			return pdf

		except ImportError:
			raise ImportError('请安装 weasyprint: pip install weasyprint')

	def _render_template(self, template: str, data: dict[str, Any]) -> str:
		"""使用简单模板引擎渲染"""
		# 处理 {{#if}} 条件
		template = self._process_conditionals(template, data)

		# 处理 {{#each}} 循环
		template = self._process_loops(template, data)

		# 处理简单变量替换
		def replace_var(match: re.Match) -> str:
			key = match.group(1).strip()
			value = self._get_nested_value(data, key)
			return str(value) if value is not None else ''

		template = re.sub(r'\{\{(\w+)\}\}', replace_var, template)

		return template

	def _process_conditionals(self, template: str, data: dict[str, Any]) -> str:
		"""处理条件语句 {{#if var}}...{{/if}}"""
		pattern = r'\{\{#if (\w+)\}\}(.*?)\{\{/if\}\}'

		def replace_conditional(match: re.Match) -> str:
			key = match.group(1)
			content = match.group(2)
			value = self._get_nested_value(data, key)

			# 如果值为真，返回内容，否则返回空
			if value and (not isinstance(value, list) or len(value) > 0):
				# 递归处理内部变量
				return self._render_template(content, data)
			return ''

		return re.sub(pattern, replace_conditional, template, flags=re.DOTALL)

	def _process_loops(self, template: str, data: dict[str, Any]) -> str:
		"""处理循环语句 {{#each var}}...{{/each}}"""
		pattern = r'\{\{#each (\w+)\}\}(.*?)\{\{/each\}\}'

		def replace_loop(match: re.Match) -> str:
			key = match.group(1)
			item_template = match.group(2)
			items = self._get_nested_value(data, key)

			if not isinstance(items, list):
				return ''

			results = []
			for i, item in enumerate(items):
				# 为每个 item 创建上下文
				if isinstance(item, dict):
					item_context = {**data, **item, '@index': i}
				else:
					item_context = {**data, 'this': item, '@index': i}

				# 渲染 item 模板
				rendered = self._render_template(item_template, item_context)
				results.append(rendered)

			return ''.join(results)

		return re.sub(pattern, replace_loop, template, flags=re.DOTALL)

	def _get_nested_value(self, data: dict[str, Any], key: str) -> Any:
		"""获取嵌套值"""
		if '.' in key:
			parts = key.split('.')
			value = data
			for part in parts:
				if isinstance(value, dict):
					value = value.get(part)
				else:
					return None
			return value
		return data.get(key)

	def _generate_html(self, resume_data: dict[str, Any], style: str) -> str:
		"""生成HTML内容（备用方法）"""
		name = resume_data.get('name', '')
		email = resume_data.get('email', '')
		phone = resume_data.get('phone', '')
		summary = resume_data.get('summary', '')
		skills = resume_data.get('skills', [])
		education = resume_data.get('education', [])
		experience = resume_data.get('experience', [])
		projects = resume_data.get('projects', [])

		styles = self._get_styles(style)

		# Build contact line
		contact_parts: list[str] = []
		if email:
			contact_parts.append('<span class="email">{}</span>'.format(email))
		if phone:
			contact_parts.append('<span class="phone">{}</span>'.format(phone))
		contact_html = '\n\t                '.join(contact_parts)

		# Build summary section
		summary_html = ''
		if summary:
			summary_html = (
				'\n\t        <section class="section summary">\n'
				'\t            <h2 class="section-title">个人总结</h2>\n'
				'\t            <p class="summary-text">{}</p>\n'
				'\t        </section>'
			).format(summary)

		# Build skills section
		skills_html = ''
		if skills:
			skill_tags = ', '.join(
				'<span class="skill-tag">{}</span>'.format(s) for s in skills
			)
			skills_html = (
				'\n\t        <section class="section skills">\n'
				'\t            <h2 class="section-title">技能</h2>\n'
				'\t            <div class="skills-list">\n'
				'\t                {}\n'
				'\t            </div>\n'
				'\t        </section>'
			).format(skill_tags)

		# Build experience section
		experience_html = ''
		if experience:
			exp_items: list[str] = []
			for exp in experience:
				item = (
					'\t            <div class="experience-item">\n'
					'\t                <div class="experience-header">\n'
					'\t                    <h3 class="company">{company}</h3>\n'
					'\t                    <span class="duration">{duration}</span>\n'
					'\t                </div>\n'
					'\t                <p class="experience-desc">{desc}</p>\n'
					'\t            </div>'
				).format(
					company=exp.get('company', ''),
					duration=exp.get('duration', ''),
					desc=exp.get('description', ''),
				)
				exp_items.append(item)
			experience_html = (
				'\n\t        <section class="section experience">\n'
				'\t            <h2 class="section-title">工作经历</h2>\n'
				+ '\n'.join(exp_items) +
				'\n\t        </section>'
			)

		# Build projects section
		projects_html = ''
		if projects:
			proj_items: list[str] = []
			for proj in projects:
				item = (
					'\t            <div class="project-item">\n'
					'\t                <h3 class="project-name">{name}</h3>\n'
					'\t                <p class="project-desc">{desc}</p>\n'
					'\t            </div>'
				).format(
					name=proj.get('name', ''),
					desc=proj.get('description', ''),
				)
				proj_items.append(item)
			projects_html = (
				'\n\t        <section class="section projects">\n'
				'\t            <h2 class="section-title">项目经历</h2>\n'
				+ '\n'.join(proj_items) +
				'\n\t        </section>'
			)

		# Build education section
		education_html = ''
		if education:
			edu_items: list[str] = []
			for edu in education:
				item = (
					'\t            <div class="education-item">\n'
					'\t                <h3 class="institution">{inst}</h3>\n'
					'\t                <p class="degree">{degree} - {field}</p>\n'
					'\t            </div>'
				).format(
					inst=edu.get('institution', ''),
					degree=edu.get('degree', ''),
					field=edu.get('field', ''),
				)
				edu_items.append(item)
			education_html = (
				'\n\t        <section class="section education">\n'
				'\t            <h2 class="section-title">教育背景</h2>\n'
				+ '\n'.join(edu_items) +
				'\n\t        </section>'
			)

		html = '''<!DOCTYPE html>
	<html lang="zh-CN">
	<head>
	    <meta charset="UTF-8">
	    <meta name="viewport" content="width=device-width, initial-scale=1.0">
	    <title>{name} - 简历</title>
	    <style>
	{css_styles}
	    </style>
	</head>
	<body>
	    <div class="resume">
	        <header class="header">
	            <h1 class="name">{name}</h1>
	            <div class="contact">
	                {contact}
	            </div>
	        </header>
	{summary_section}
	{skills_section}
	{experience_section}
	{projects_section}
	{education_section}
	    </div>
	</body>
	</html>'''.format(
			name=name,
			css_styles=styles,
			contact=contact_html,
			summary_section=summary_html,
			skills_section=skills_html,
			experience_section=experience_html,
			projects_section=projects_html,
			education_section=education_html,
		)

		return html

	def _generate_markdown(self, resume_data: dict[str, Any]) -> str:
		"""Generate Markdown output in jobpilot-rich style"""
		lines: list[str] = []

		name = resume_data.get("name", "")
		email = resume_data.get("email", "")
		phone = resume_data.get("phone", "")
		location = resume_data.get("location", "")

		# Header with emoji contact line
		lines.append(f"# {name}")
		lines.append("")
		contact_parts: list[str] = []
		if location:
			contact_parts.append(f"📍 {location}")
		if email:
			contact_parts.append(f"📧 {email}")
		if phone:
			contact_parts.append(f"📱 {phone}")
		if contact_parts:
			lines.append("> " + "  |  ".join(contact_parts))
		lines.append("")

		# Summary
		summary = resume_data.get("summary", "")
		if summary:
			lines.append("## 🌟 Summary")
			lines.append("")
			lines.append(summary)
			lines.append("")

		# Skills as inline code tags
		skills: list[str] = resume_data.get("skills", [])
		if skills:
			lines.append("## 🛠 Skills")
			lines.append("")
			skill_tags = " ".join(f"`{s}`" for s in skills)
			lines.append(skill_tags)
			lines.append("")

		# Experience with bullet points
		experience: list[dict] = resume_data.get("experience", [])
		if experience:
			lines.append("## 💼 Experience")
			lines.append("")
			for exp in experience:
				company = exp.get("company", "")
				position = exp.get("position", "")
				duration = exp.get("duration", "")
				desc = exp.get("description", "")

				header = f"### {company}"
				if position:
					header += f" | {position}"
				if duration:
					header += f" | {duration}"
				lines.append(header)
				lines.append("")

				if desc:
					for point in desc.split("\n"):
						point = point.strip()
						if point:
							lines.append(f"- {point}")
					lines.append("")

		# Projects with tech tags
		projects: list[dict] = resume_data.get("projects", [])
		if projects:
			lines.append("## 🚀 Projects")
			lines.append("")
			for proj in projects:
				pname = proj.get("name", "")
				pdesc = proj.get("description", "")
				pduration = proj.get("duration", "")
				techs: list[str] = proj.get("technologies", [])

				lines.append(f"### {pname}")
				if pduration:
					lines.append(f"*{pduration}*")
				if techs:
					lines.append("")
					tech_tags = " ".join(f"`{t}`" for t in techs)
					lines.append(tech_tags)
				if pdesc:
					lines.append("")
					lines.append(pdesc)
				lines.append("")

		# Education
		education: list[dict] = resume_data.get("education", [])
		if education:
			lines.append("## 🎓 Education")
			lines.append("")
			for edu in education:
				institution = edu.get("institution", "")
				degree = edu.get("degree", "")
				field = edu.get("field", "")
				start_date = edu.get("start_date", "")
				end_date = edu.get("end_date", "")
				time_range = f" ({start_date} - {end_date})" if start_date else ""
				lines.append(f"- **{institution}** · {degree} · {field}{time_range}")
			lines.append("")

		return "\n".join(lines)
