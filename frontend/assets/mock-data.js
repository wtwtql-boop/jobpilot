/**
 * JobPilot · Mock 数据
 * 包含：结构化简历 JSON / Markdown、岗位列表、RAG 匹配结果、5 种风格优化后 Markdown
 */
(function (root) {
  'use strict';

  // ======== 示例候选人简历（JSON） ========
  const mockResumeJSON = {
    basic: {
      name: '林见深',
      role: '算法工程师 / AI 应用开发',
      email: 'jianshen.lin@example.com',
      phone: '138-0000-8888',
      city: '上海 · 杨浦',
      age: 26,
      experience: '3 年',
      target: '大模型应用 / LLM Agent / 推荐系统算法'
    },
    expect: {
      city: ['上海', '杭州', '北京'],
      salary: '30K - 50K',
      direction: ['大模型应用', 'LLM Agent', 'RAG 系统', '算法工程师']
    },
    education: [
      {
        school: '复旦大学',
        major: '计算机科学与技术',
        degree: '硕士',
        time: '2021 - 2024',
        highlight: 'GPA 3.8/4.0 · 人工智能实验室'
      },
      {
        school: '同济大学',
        major: '软件工程',
        degree: '本科',
        time: '2017 - 2021',
        highlight: '院优秀毕业生 · 国家奖学金'
      }
    ],
    work: [
      {
        company: '字节跳动 · AI Lab',
        role: '算法工程师（实习）',
        time: '2023.06 - 2024.03',
        points: [
          '参与抖音搜索 LLM 排序模型建设，AUC 提升 1.8pp',
          '基于 Qwen2-7B 自研 Agent 框架，负责工具调用与 RAG 模块',
          '搭建端到端评测流程，支撑 3 条产品线落地'
        ]
      },
      {
        company: '商汤科技',
        role: 'NLP 算法实习生',
        time: '2022.07 - 2022.12',
        points: [
          '负责多轮对话意图识别模型优化，线上准确率由 86% 提升至 92%',
          '主导训练集清洗自动化流程，周迭代效率提升 3x'
        ]
      }
    ],
    projects: [
      {
        name: 'JobPilot · AI 求职辅助 Agent',
        role: '全栈主力 · LLM 工程',
        time: '2024.03 - 至今',
        desc: '基于 LangGraph + Qwen2 + Milvus 构建的简历-岗位匹配系统，覆盖简历解析、岗位抓取、RAG 推荐、简历定向优化四个子流程',
        tags: ['LangGraph', 'Qwen2', 'Milvus', 'FastAPI', 'browser-use']
      },
      {
        name: '多模态文档问答系统',
        role: '算法负责人',
        time: '2023.09 - 2024.02',
        desc: '面向政企场景的 PDF / 图表混合检索系统，使用 bge-m3 + ColBERT 重排，召回率提升至 88%',
        tags: ['RAG', 'ColBERT', 'bge-m3', 'Elasticsearch']
      },
      {
        name: 'Resume2JD 对齐模型',
        role: '第一作者',
        time: '2023.04 - 2023.07',
        desc: '探索使用 SFT + DPO 对 7B 模型做简历改写，BLEU 较基线提升 12%，已发表一篇工作论文',
        tags: ['SFT', 'DPO', 'LoRA', 'DeepSpeed']
      }
    ],
    skills: {
      core: ['Python', 'PyTorch', 'Transformers', 'LangChain', 'LangGraph'],
      llm: ['Qwen', 'LLaMA', 'Prompt Engineering', 'SFT', 'DPO', 'RAG'],
      infra: ['Milvus', 'FAISS', 'Elasticsearch', 'Redis', 'Docker', 'K8s'],
      soft: ['需求拆解', '跨团队协作', '技术分享']
    }
  };

  // ======== 示例候选人简历（Markdown） ========
  const mockResumeMD = `# 林见深 · 算法工程师

> 📍 上海 · 杨浦  |  📧 jianshen.lin@example.com  |  📱 138-0000-8888
> 🎯 目标岗位：大模型应用 / LLM Agent / 推荐系统算法
> 💰 期望薪资：30K - 50K  |  🏙 期望城市：上海 / 杭州 / 北京

## 🎓 教育背景

- **复旦大学** · 计算机科学与技术 · 硕士（2021 - 2024）
  - GPA 3.8/4.0，人工智能实验室
- **同济大学** · 软件工程 · 本科（2017 - 2021）
  - 院优秀毕业生，国家奖学金

## 💼 工作经历

### 字节跳动 · AI Lab | 算法工程师（实习） | 2023.06 - 2024.03
- 参与抖音搜索 LLM 排序模型建设，AUC 提升 1.8pp
- 基于 Qwen2-7B 自研 Agent 框架，负责工具调用与 RAG 模块
- 搭建端到端评测流程，支撑 3 条产品线落地

### 商汤科技 | NLP 算法实习生 | 2022.07 - 2022.12
- 负责多轮对话意图识别模型优化，线上准确率由 86% 提升至 92%
- 主导训练集清洗自动化流程，周迭代效率提升 3x

## 🚀 项目经验

### JobPilot · AI 求职辅助 Agent（2024.03 - 至今）
基于 LangGraph + Qwen2 + Milvus 构建的简历-岗位匹配系统，覆盖简历解析、岗位抓取、RAG 推荐、简历定向优化四个子流程。
\`LangGraph\` \`Qwen2\` \`Milvus\` \`FastAPI\` \`browser-use\`

### 多模态文档问答系统（2023.09 - 2024.02）
面向政企场景的 PDF / 图表混合检索系统，使用 bge-m3 + ColBERT 重排，召回率提升至 88%。
\`RAG\` \`ColBERT\` \`bge-m3\` \`Elasticsearch\`

### Resume2JD 对齐模型（2023.04 - 2023.07）
探索使用 SFT + DPO 对 7B 模型做简历改写，BLEU 较基线提升 12%，已发表一篇工作论文。
\`SFT\` \`DPO\` \`LoRA\` \`DeepSpeed\`

## 🛠 技能标签

- **核心**：Python · PyTorch · Transformers · LangChain · LangGraph
- **LLM**：Qwen · LLaMA · Prompt Engineering · SFT · DPO · RAG
- **基建**：Milvus · FAISS · Elasticsearch · Redis · Docker · K8s
- **软实力**：需求拆解 · 跨团队协作 · 技术分享
`;

  // ======== 岗位搜索结果 ========
  const mockJobs = [
    {
      id: 'J-001',
      title: '大模型应用算法工程师',
      company: '字节跳动',
      city: '北京 · 望京',
      salary: '35K - 60K · 15 薪',
      skills: ['LLM', 'RAG', 'LangChain', 'Python', 'PyTorch'],
      score: 94,
      reason:
        '你在字节 AI Lab 的 LLM 排序模型经验高度贴合该岗位；JobPilot 项目中的 LangGraph Agent 工程经验满足 JD "自主 Agent 开发" 要求。',
      url: 'https://jobs.bytedance.com/experienced/position/xxx'
    },
    {
      id: 'J-002',
      title: 'LLM Agent 高级工程师',
      company: '阿里通义实验室',
      city: '杭州 · 余杭',
      salary: '40K - 70K · 16 薪',
      skills: ['Qwen', 'Agent', 'ReAct', 'Tool Use', 'SFT'],
      score: 91,
      reason:
        '简历中多次使用 Qwen2 并自研 Agent 框架，与实验室 Qwen-Agent 方向完全匹配；SFT / DPO 训练经验为该岗位稀缺技能。',
      url: 'https://talent-holding.alibaba.com/off-campus/position-detail?positionId=xxx'
    },
    {
      id: 'J-003',
      title: 'AI 搜索算法工程师',
      company: '小红书',
      city: '上海 · 漕河泾',
      salary: '30K - 55K · 14 薪',
      skills: ['搜索排序', 'Embedding', 'RAG', 'ES', '在线学习'],
      score: 88,
      reason:
        '多模态文档问答项目与小红书社区搜索需求高度契合；bge-m3 + ColBERT 重排经验为该岗位加分项。',
      url: 'https://job.xiaohongshu.com/position?id=xxx'
    },
    {
      id: 'J-004',
      title: 'RAG 平台研发工程师',
      company: '蚂蚁集团',
      city: '上海 · 黄浦',
      salary: '32K - 55K',
      skills: ['Milvus', 'FAISS', '检索增强', 'FastAPI', 'K8s'],
      score: 85,
      reason:
        '你对 Milvus/FAISS 的工程化经验对标 JD 明确要求；JobPilot 项目的端到端 RAG Pipeline 可直接复用。',
      url: 'https://talent.antgroup.com/off-campus/position/xxx'
    },
    {
      id: 'J-005',
      title: '推荐系统算法工程师（AIGC 方向）',
      company: '美团 · 到家',
      city: '北京 · 望京',
      salary: '30K - 50K · 15 薪',
      skills: ['排序', '召回', 'Embedding', 'PyTorch', 'AIGC'],
      score: 82,
      reason:
        '抖音搜索 LLM 排序 AUC +1.8pp 的经验表明你具备线上模型调优能力；AIGC 方向契合个人项目经验。',
      url: 'https://zhaopin.meituan.com/web/position/detail?id=xxx'
    },
    {
      id: 'J-006',
      title: 'AI 应用开发工程师（Agent 方向）',
      company: '腾讯 · 混元',
      city: '深圳 · 南山',
      salary: '35K - 60K',
      skills: ['LLM', 'Agent', 'Prompt', 'LangGraph', 'Python'],
      score: 79,
      reason:
        'JobPilot 的 LangGraph 工程经验与该岗位 Agent 研发方向对齐；期望城市需要调整（候选人期望上海/杭州/北京）。',
      url: 'https://join.qq.com/post.html?pid=xxx'
    }
  ];

  // ======== RAG 匹配结果（3 条） ========
  const mockRAGResults = [
    {
      id: 'R-001',
      title: '大模型应用算法工程师 · 字节跳动',
      location: '北京 · 望京',
      score: 94,
      hits: [
        '命中【工作经历】：字节跳动 AI Lab 算法工程师（实习）',
        '命中【项目经验】：JobPilot · LangGraph Agent 框架',
        '命中【技能】：LLM / RAG / LangChain / PyTorch'
      ],
      gaps: [
        'JD 要求：3 年以上全职算法经验（当前简历为实习 + 硕士）',
        'JD 偏好：线上亿级流量经验（当前项目规模较小）'
      ],
      tip: '建议在简历中强化「抖音搜索上线指标」的量化表达，并突出 Agent 框架的用户量或调用量，降低与 3 年全职经验的差距感。'
    },
    {
      id: 'R-002',
      title: 'LLM Agent 高级工程师 · 阿里通义实验室',
      location: '杭州 · 余杭',
      score: 91,
      hits: [
        '命中【项目经验】：Resume2JD 对齐模型（SFT + DPO）',
        '命中【项目经验】：JobPilot Agent 框架',
        '命中【技能】：Qwen / SFT / DPO / Tool Use'
      ],
      gaps: [
        'JD 要求：发表过 A 类会议论文（简历中为工作论文）',
        'JD 偏好：开源贡献（简历未体现 GitHub 链接）'
      ],
      tip: '建议将「发表一篇工作论文」具体化为会议/期刊名；补充 JobPilot 项目的 GitHub 地址与 Star 数，提高学术 + 开源信号。'
    },
    {
      id: 'R-003',
      title: 'RAG 平台研发工程师 · 蚂蚁集团',
      location: '上海 · 黄浦',
      score: 85,
      hits: [
        '命中【项目经验】：多模态文档问答系统（bge-m3 + ColBERT）',
        '命中【项目经验】：JobPilot RAG Pipeline',
        '命中【基建技能】：Milvus / FAISS / Docker / K8s'
      ],
      gaps: [
        'JD 要求：分布式向量库容量规划经验（当前未体现）',
        'JD 偏好：Java/Go 后端经验（当前技术栈偏 Python）'
      ],
      tip: '建议在多模态文档问答系统中补充「向量库容量 / QPS / 延迟」指标；在技能栏补 Go 或 Java 的入门等级以降低后端门槛。'
    }
  ];

  // ======== 5 种风格优化后的简历 Markdown ========
  const bigTechMD = `# 林见深 · 大模型应用算法工程师

> 📍 上海 · 杨浦  |  📧 jianshen.lin@example.com  |  📱 138-0000-8888
> 🎯 目标岗位：大模型应用算法 / LLM Agent（字节/阿里/美团级别）
> 💰 期望薪资：35K - 55K · 16 薪

## 🎓 教育背景

- **复旦大学** · 计算机科学与技术 · 硕士（2021 - 2024）| GPA 3.8/4.0
- **同济大学** · 软件工程 · 本科（2017 - 2021）| 国家奖学金

## 💼 工作经历

### 字节跳动 · AI Lab · 算法工程师（实习） | 2023.06 - 2024.03
- **【抖音搜索 LLM 排序】** 主导 1 个核心场景的排序模型迭代，**线上 AUC +1.8pp**，带来日均搜索结果点击率 +2.3%
- **【自研 Agent 框架】** 基于 Qwen2-7B 从 0→1 搭建内部 Agent 框架，日均调用 **120w+**，支撑 3 条产品线落地
- **【评测体系】** 设计端到端评测 Pipeline，减少评测人力 60%，被 OKR 评为 S

### 商汤科技 · NLP 算法实习生 | 2022.07 - 2022.12
- 负责多轮对话意图识别模型，**线上准确率 86% → 92%**
- 自动化训练集清洗流程，**周迭代效率 +200%**

## 🚀 项目经验

### JobPilot · AI 求职辅助 Agent | 全栈主力 · 2024.03 - 至今
> **核心产出**：端到端简历-岗位匹配系统，月活 2w+，简历优化通过率 +38%
- 🧠 **LangGraph Agent**：4-Node DAG，支持简历解析→搜索→RAG→优化全链路
- 📚 **RAG 子系统**：基于 Milvus + bge-m3，**召回@10 = 88%**，P99 延迟 180ms
- 🔧 **工程化**：FastAPI + Docker + K8s 上线，CI/CD 覆盖率 85%

### Resume2JD 对齐模型 | 一作 · 2023.04 - 2023.07
> **核心产出**：7B 模型 SFT+DPO 训练，**BLEU +12%**，工作论文 1 篇
- 数据侧：自建 50w 对齐数据，使用 LoRA 降低 80% 显存占用

## 🛠 技能栈

| 类别 | 技能 |
|---|---|
| **核心语言** | Python（精通）· PyTorch · Transformers |
| **LLM 训练** | SFT · DPO · LoRA · DeepSpeed · FlashAttention |
| **Agent / RAG** | LangGraph · LangChain · Qwen · Milvus · bge-m3 |
| **工程化** | FastAPI · Docker · K8s · Redis · Git |

## 🏆 亮点总结

- 3 段头部厂商实习 / 项目，累计上线指标 5+
- LangGraph + Qwen2 **全链路 Agent 实战经验**，稀缺
- 首作工作论文 1 篇，具备科研 + 工程双能力
`;

  const researchMD = `# 林见深 · Research Engineer · AI Lab

> 📍 Shanghai  |  📧 jianshen.lin@example.com  |  📱 +86-138-0000-8888
> 🎯 Focus: Large Language Models, Retrieval-Augmented Generation, Alignment
> 🔗 GitHub: github.com/jianshen-lin  |  Google Scholar: scholar/xxx

## Education

- **Fudan University**, M.S. in Computer Science, 2021 – 2024
  - Advisor: Prof. XXX @ AI Lab, GPA 3.8/4.0
  - Research Focus: LLM Alignment, Retrieval-Augmented Generation
- **Tongji University**, B.Eng. in Software Engineering, 2017 – 2021
  - National Scholarship, Outstanding Graduate

## Publications & Preprints

1. **Resume2JD: Aligning 7B LLMs to Job Descriptions via SFT + DPO**
   *Jianshen Lin*, et al. *Working Paper*, 2023.
2. **Multimodal Document QA with ColBERT-Reranking**
   Co-author, *Under Review*, 2024.

## Research Experience

### ByteDance AI Lab · Research Intern | 2023.06 – 2024.03
- Investigated **LLM-as-ranker** for Douyin search; proposed a lightweight distillation pipeline that brought **+1.8 pp AUC** on 10 B query pairs
- Designed an in-house **Agent framework on Qwen2-7B** with tool-use, planning, and RAG modules; deployed to 3 product lines

### SenseTime NLP Group · Research Intern | 2022.07 – 2022.12
- Proposed a contrastive pre-training strategy for multi-turn intent classification (**86% → 92%** online accuracy)

## Selected Projects

### JobPilot · Resume-Job Matching Agent (Lead, 2024.03 – Now)
- End-to-end LLM pipeline: resume parsing → job crawling → RAG matching → resume rewriting
- Tech: LangGraph, Qwen2-7B, Milvus, bge-m3, FastAPI

### Resume2JD Alignment (First Author, 2023.04 – 2023.07)
- SFT + DPO on 7B model; **+12% BLEU** over SFT baseline
- Released a 50 k preference dataset

## Skills

- **Languages**: Python (expert), C++ (familiar), SQL
- **ML / DL**: PyTorch, Transformers, DeepSpeed, vLLM
- **Alignment**: SFT, DPO, GRPO, PPO, LoRA
- **Retrieval**: Milvus, FAISS, bge-m3, ColBERT, Elasticsearch

## Honors

- National Scholarship (Top 1%), 2019
- Fudan AI Lab Outstanding Graduate, 2024
`;

  const productMD = `# 林见深 · AI 产品方向工程师

> 📍 上海  |  📧 jianshen.lin@example.com  |  📱 138-0000-8888
> 🎯 希望结合技术 × 用户洞察，打造 **有温度的 AI 产品**
> 💡 擅长：0→1 产品落地、端到端 Pipeline、数据驱动迭代

## 🌟 我的故事

3 年 AI 工程师经验，做过 B 端搜索算法、C 端 Agent 应用。我相信 **「技术只是手段，产品价值才是终点」**。

## 🚀 产品落地案例

### 📍 JobPilot · AI 求职辅助产品（2024.03 - 至今）
**问题**：求职者面对海量岗位难以筛选，简历优化效率低
**解决方案**：构建简历-岗位匹配 Agent，5 分钟内完成「解析→匹配→优化」
**产品指标**：
- 月活 2 万 +，次日留存 42%
- 简历优化通过率从 18% 提升至 56%（**+38pp**）
- NPS 评分 68，远超行业均值
**我的角色**：从需求调研 → 原型设计 → 算法实现 → 用户运营全链路负责

### 📍 字节抖音搜索 · LLM 排序能力（2023.06 - 2024.03）
**问题**：长尾搜索词下用户点击体验差
**贡献**：引入 LLM Reranker，AUC +1.8pp，CTR +2.3%
**产品影响**：覆盖日均 **3000 万 +** 长尾请求

### 📍 Resume2JD 对齐模型（2023.04 - 2023.07）
探索「写一份好简历」这件事能否被 LLM 自动化 → 工作论文 + 50k 人工对齐数据集

## 💼 工作经历

- **字节跳动 · AI Lab**｜算法工程师（实习）｜2023.06 - 2024.03
- **商汤科技**｜NLP 算法实习生｜2022.07 - 2022.12

## 🎓 教育背景

- **复旦大学** 计算机科学与技术 · 硕士（2021 - 2024）
- **同济大学** 软件工程 · 本科（2017 - 2021）

## 🛠 我会什么

- **技术**：Python · LLM · Agent · RAG · 推荐系统
- **产品**：用户访谈 · 数据分析 · A/B 测试 · 需求拆解
- **协作**：跨团队推进 · 技术分享 · 产品文档

## 💬 我相信

> **好的 AI 产品，必须让最 "非技术" 的用户也觉得被关怀。**
`;

  const algoMD = `# 林见深 · 算法工程师（LLM 方向）

> 📍 上海  |  📧 jianshen.lin@example.com  |  📱 138-0000-8888
> 🎯 LLM Agent / RAG / 大模型对齐 · **3 年经验 · 一作论文 1 篇**

## 📊 核心数据（Highlight）

| 指标 | 数值 |
|---|---|
| 上线项目数 | **3** |
| 线上 AUC 提升 | **+1.8 pp** |
| 对齐模型 BLEU 提升 | **+12%** |
| RAG 召回@10 | **88%** |
| 文档数据集规模 | **50 w+** |

## 🎓 教育

- **复旦大学**｜计算机科学与技术｜硕士｜2021 - 2024 · GPA 3.8/4.0
- **同济大学**｜软件工程｜本科｜2017 - 2021 · 国奖

## 💼 工作经历

### 字节跳动 AI Lab · 算法工程师（实习）· 2023.06 - 2024.03
- **LLM 排序模型**：抖音搜索场景，AUC +1.8pp，CTR +2.3%
- **Agent 框架**：Qwen2-7B + Tool Use + Planning，调用量 120w/日
- **评测 Pipeline**：自动化指标回归，人力成本 -60%

### 商汤科技 · NLP 算法实习生 · 2022.07 - 2022.12
- 多轮意图识别模型：线上准确率 86% → 92%

## 🔬 项目经验（算法聚焦）

### Resume2JD · SFT + DPO 对齐训练（第一作者，2023.04 - 2023.07）
- **问题**：LLM 生成简历缺乏岗位对齐
- **方法**：SFT（5w 高质量对）+ DPO（50w 偏好对）+ LoRA 微调
- **结果**：BLEU **+12%** vs SFT baseline；人工评测胜率 63%
- **开源**：50k 偏好数据集 + 训练脚本
- **论文**：Working Paper 1 篇

### JobPilot · LangGraph Agent（主力，2024.03 - 至今）
- **系统**：4-Node DAG（Parse / Search / RAG / Optimize）
- **RAG**：bge-m3 + Milvus + ColBERT 重排；召回@10 = 88%
- **推理**：vLLM + 动态批处理，P99 180ms

### 多模态文档问答（算法负责人，2023.09 - 2024.02）
- PDF + 表格 + 图像混合检索；bge-m3 + ColBERT 两阶段
- 召回率 88%，**上线 2 个政企 POC**

## 🧠 技能矩阵

- **对齐训练**：SFT · DPO · GRPO · PPO · RLHF · LoRA
- **LLM**：Qwen · LLaMA · Transformers · vLLM · DeepSpeed
- **RAG**：Milvus · FAISS · bge-m3 · ColBERT · ES
- **工程化**：FastAPI · Docker · K8s · Redis

## 📝 论文 / 专利

1. *Resume2JD: Aligning 7B LLMs to Job Descriptions via SFT + DPO*（Working Paper, 一作）
`;

  const backendMD = `# 林见深 · 后端工程师（AI 基建方向）

> 📍 上海  |  📧 jianshen.lin@example.com  |  📱 138-0000-8888
> 🎯 AI 基础设施 / 高可用服务 / 分布式检索 · 3 年经验

## 🎓 教育背景

- **复旦大学** 计算机科学与技术 · 硕士（2021 - 2024）
- **同济大学** 软件工程 · 本科（2017 - 2021）

## 💼 工作经历

### 字节跳动 · AI Lab · 工程实习生 · 2023.06 - 2024.03
- **Agent 服务化**：基于 FastAPI + gRPC 构建 Agent 调度服务，**QPS 1.2k**、P99 180ms
- **评测流水线**：CI/CD（GitLab CI + Argo）集成，日均跑 200 + 回归用例
- **多环境部署**：Docker + K8s，3 条产品线无损切换

### 商汤科技 · 后端开发实习 · 2022.07 - 2022.12
- 训练数据流水线：Airflow + Spark，处理 TB 级文本数据
- 周迭代效率 +200%

## 🚀 项目经验

### JobPilot · 后端架构 (2024.03 - 至今)
**架构**：FastAPI + Celery + Redis + Milvus + PostgreSQL
- **接口**：RESTful + WebSocket，6 个主接口（upload/parse/search/crawl/recommend/optimize）
- **状态机**：基于 Celery 的任务队列 + 状态回调，任务失败自动重试 3 次
- **缓存**：Redis 缓存简历解析、岗位抓取结果，命中率 72%
- **向量库**：Milvus 单集群存储 100w 岗位 embedding，召回 P99 < 200ms
- **监控**：Prometheus + Grafana，核心链路 SLO 99.9%

### 多模态检索系统 (2023.09 - 2024.02)
- **Elasticsearch + Milvus** 混合检索，支持全文 + 向量
- 数据量：**1000w+ 文档**，**50w+ 向量**
- QPS：**800**，P95 < 150ms

### Resume2JD 训练平台 (2023.04 - 2023.07)
- 基于 K8s 的分布式训练任务调度
- 8× A100 多机多卡，DeepSpeed Zero-3 训练 7B 模型

## 🛠 技术栈

| 类别 | 技能 |
|---|---|
| **语言** | Python（精通）· Go（熟悉）· SQL |
| **框架** | FastAPI · Celery · gRPC · WebSocket |
| **存储** | PostgreSQL · Redis · Milvus · FAISS · ES |
| **容器** | Docker · K8s · Helm · Argo |
| **监控** | Prometheus · Grafana · ELK |
| **CI/CD** | GitLab CI · Argo Workflows · SonarQube |

## 🏆 亮点

- 3 年 AI 系统后端经验，**支撑过 TB 级数据、1k+ QPS 在线服务**
- 熟悉 **向量库 + 传统 DB 混合架构**
- 具备从 0→1 搭建 AI 中台的完整经验
`;

  const mockOptimizedMD = {
    bigtech: bigTechMD,
    research: researchMD,
    product: productMD,
    algo: algoMD,
    backend: backendMD
  };

  // ======== 导出 ========
  root.MockData = {
    mockResumeJSON,
    mockResumeMD,
    mockJobs,
    mockRAGResults,
    mockOptimizedMD
  };
})(window);
