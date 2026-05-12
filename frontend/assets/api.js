/**
 * JobPilot · API 封装层（前后端真实交互版）
 *
 * 提供两类接口：
 *   1) REST 一问一答（用于上传 / 简单查询）
 *      - uploadResume(file)            POST /upload_resume     · multipart/form-data
 *      - parseResume(fileId)           POST /parse_resume      · application/json
 *      - searchJobs(resumeJSON)        POST /search_jobs       · application/json
 *      - crawlJobs(urls)               POST /crawl_jobs        · application/json
 *      - recommendJobs(resumeJSON, k)  POST /recommend_jobs    · application/json
 *      - optimizeResume(resumeMD, st)  POST /optimize_resume   · application/json
 *
 *   2) SSE 流式（用于 Agent 思考过程 / token 级输出）
 *      - streamSearchJobs(payload, h)        POST /stream/search_jobs
 *      - streamRecommendJobs(payload, h)     POST /stream/recommend_jobs
 *      - streamOptimizeResume(payload, h)    POST /stream/optimize_resume
 *
 * SSE 事件协议（详见 assets/api-contract.md）：
 *   event: stage           { stage, label, status: "running"|"done"|"error" }
 *   event: thought         { text }
 *   event: tool            { name, params, result?, status }
 *   event: query           { queries: [...] }                ← 仅 search
 *   event: job             { ...单个岗位 }                    ← 仅 search
 *   event: token           { delta }                         ← 仅 optimize
 *   event: recommendation  { ...单条 RAG 结果 }               ← 仅 recommend
 *   event: result          { ...最终汇总 }
 *   event: error           { message, code? }
 *   event: done            {}
 *
 * 处理器写法示例：
 *   JobPilotAPI.streamSearchJobs(payload, {
 *     onThought:        ({text}) => ...,
 *     onTool:           (tool) => ...,
 *     onQuery:          ({queries}) => ...,
 *     onJob:            (job) => ...,
 *     onResult:         (final) => ...,
 *     onError:          ({message}) => ...,
 *     onDone:           () => ...,
 *   });
 *
 * Mock 模式（JOBPILOT_CONFIG.mock === true）：
 *   - REST 接口返回 mock-data.js 的硬编码数据
 *   - SSE 接口同步触发各事件，模拟服务端推送
 */
(function (root) {
  'use strict';

  const CFG = root.JOBPILOT_CONFIG;
  const MD = () => root.MockData;

  /* =========================================================
   * 通用工具
   * ========================================================= */
  function delay(ms, value) {
    return new Promise((resolve) => setTimeout(() => resolve(value), ms));
  }

  function withTimeout(ctrl, ms) {
    if (!ms) return null;
    return setTimeout(() => ctrl.abort(new DOMException('timeout', 'TimeoutError')), ms);
  }

  /** 统一 REST 请求（JSON in / JSON out） */
  async function requestJSON(path, body, opts = {}) {
    const ctrl = new AbortController();
    const timer = withTimeout(ctrl, opts.timeoutMs ?? CFG.timeoutMs);
    try {
      const res = await fetch(CFG.baseUrl + path, {
        method: opts.method || 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: ctrl.signal
      });
      if (!res.ok) {
        const text = await res.text().catch(() => '');
        throw new APIError(`HTTP ${res.status} ${res.statusText}`, res.status, text);
      }
      return await res.json();
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  /** multipart 上传 */
  async function requestMultipart(path, formData, opts = {}) {
    const ctrl = new AbortController();
    const timer = withTimeout(ctrl, opts.timeoutMs ?? CFG.timeoutMs);
    try {
      const res = await fetch(CFG.baseUrl + path, {
        method: 'POST',
        body: formData,
        signal: ctrl.signal
      });
      if (!res.ok) {
        const text = await res.text().catch(() => '');
        throw new APIError(`HTTP ${res.status} ${res.statusText}`, res.status, text);
      }
      return await res.json();
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  /** 自定义错误类，便于上层 UI 区分 */
  class APIError extends Error {
    constructor(message, status, body) {
      super(message);
      this.name = 'APIError';
      this.status = status;
      this.body = body;
    }
  }

  /* =========================================================
   * SSE 流式调用
   * ========================================================= */
  /**
   * 用 fetch + ReadableStream 实现 POST 的 SSE。
   * （原生 EventSource 只支持 GET，且不能带自定义 body）
   *
   * @param {string} path 例如 '/stream/search_jobs'
   * @param {object} body 请求体
   * @param {object} handlers { onStage, onThought, onTool, onQuery, onJob,
   *                            onToken, onRecommendation, onResult, onError, onDone }
   * @returns {{ abort: Function, done: Promise<void> }}
   */
  function sseStream(path, body, handlers, opts = {}) {
    const ctrl = new AbortController();
    let aborted = false;
    const abort = () => {
      aborted = true;
      try { ctrl.abort(); } catch (e) {}
    };

    const done = (async () => {
      let res;
      try {
        res = await fetch(CFG.sseBaseUrl + path, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Accept: 'text/event-stream'
          },
          body: JSON.stringify(body || {}),
          signal: ctrl.signal
        });
      } catch (e) {
        if (!aborted) handlers.onError?.({ message: '网络错误：' + e.message });
        handlers.onDone?.();
        return;
      }

      if (!res.ok) {
        const text = await res.text().catch(() => '');
        handlers.onError?.({ message: `HTTP ${res.status}`, body: text });
        handlers.onDone?.();
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buf = '';

      // 兼容 sse-starlette 的 \r\n\r\n 分隔符（标准 SSE 也允许 \n\n）
      const SEP_RE = /\r?\n\r?\n/;

      try {
        while (true) {
          const { value, done: streamDone } = await reader.read();
          if (streamDone) break;
          buf += decoder.decode(value, { stream: true });

          // 用正则切分，逐个事件块处理
          let match;
          while ((match = SEP_RE.exec(buf)) !== null) {
            const raw = buf.slice(0, match.index);
            buf = buf.slice(match.index + match[0].length);
            const evt = parseSSEChunk(raw);
            if (evt) dispatchSSE(evt, handlers);
          }
        }
        // flush 剩余
        if (buf.trim()) {
          const evt = parseSSEChunk(buf);
          if (evt) dispatchSSE(evt, handlers);
        }
      } catch (e) {
        if (!aborted) handlers.onError?.({ message: 'SSE 解析失败：' + e.message });
      } finally {
        handlers.onDone?.();
      }
    })();

    return { abort, done };
  }

  function parseSSEChunk(raw) {
    if (!raw || !raw.trim()) return null;
    let event = 'message';
    const dataLines = [];
    for (const line of raw.split(/\r?\n/)) {
      if (line.startsWith('event:')) event = line.slice(6).trim();
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
      // 忽略 id: / retry: / 空行 / 注释行(:开头)
    }
    if (!dataLines.length) return null;
    const dataStr = dataLines.join('\n');
    let data;
    try { data = JSON.parse(dataStr); } catch { data = dataStr; }
    return { event, data };
  }

  function dispatchSSE({ event, data }, h) {
    switch (event) {
      case 'stage':           h.onStage?.(data); break;
      case 'thought':         h.onThought?.(data); break;
      case 'tool':            h.onTool?.(data); break;
      case 'query':           h.onQuery?.(data); break;
      case 'job':             h.onJob?.(data); break;
      case 'token':           h.onToken?.(data); break;
      case 'recommendation':  h.onRecommendation?.(data); break;
      case 'result':          h.onResult?.(data); break;
      case 'error':           h.onError?.(data); break;
      case 'done':            h.onDone?.(data); break;
      default:                h.onMessage?.({ event, data });
    }
  }

  /* =========================================================
   * Mock 流式：在前端模拟一个 SSE 序列
   * ========================================================= */
  async function mockStream(events, handlers) {
    let aborted = false;
    const ctrl = { abort: () => { aborted = true; } };
    const done = (async () => {
      try {
        for (const evt of events) {
          if (aborted) break;
          if (evt.delay) await delay(evt.delay);
          if (aborted) break;
          dispatchSSE(evt, handlers);
        }
      } finally {
        if (!aborted) handlers.onDone?.();
      }
    })();
    return { abort: ctrl.abort, done };
  }

  /* =========================================================
   * REST 接口实现
   * ========================================================= */
  const API = {
    /* ---------- 1. 上传简历 ---------- */
    async uploadResume(file) {
      if (CFG.mock) {
        await delay(600);
        return {
          fileId: 'file_' + Date.now(),
          fileName: file?.name || 'resume.pdf',
          size: file?.size || 0,
          mime: file?.type || 'application/pdf'
        };
      }
      const fd = new FormData();
      fd.append('file', file);
      return requestMultipart('/upload_resume', fd);
    },

    /* ---------- 2. 简历结构化解析 ---------- */
    async parseResume(fileId) {
      if (CFG.mock) {
        await delay(1400);
        return {
          fileId,
          resumeJSON: MD().mockResumeJSON,
          resumeMD: MD().mockResumeMD
        };
      }
      return requestJSON('/parse_resume', { fileId });
    },

    /* ---------- 3. 岗位搜索（一次性） ---------- */
    async searchJobs(resumeJSON) {
      if (CFG.mock) {
        await delay(1200);
        return {
          queries: [
            '大模型 应用 工程师 上海',
            'LLM Agent 算法工程师',
            'RAG 检索增强 Milvus 工程师',
            '推荐系统 算法 AUC',
            'Qwen 对齐 SFT DPO'
          ],
          jobs: MD().mockJobs
        };
      }
      return requestJSON('/search_jobs', { resumeJSON });
    },

    /* ---------- 4. browser-use 抓取 ---------- */
    async crawlJobs(urls) {
      if (CFG.mock) {
        await delay(1500);
        return {
          pages: (urls || []).map((u, i) => ({
            url: u,
            size: 18 + i * 3,
            title: `Job Detail Page #${i + 1}`,
            chunks: 24 + i * 4
          }))
        };
      }
      return requestJSON('/crawl_jobs', { urls });
    },

    /* ---------- 5. RAG 推荐（一次性） ---------- */
    async recommendJobs(resumeJSON, topK) {
      if (CFG.mock) {
        await delay(1400);
        return {
          topK: topK || 3,
          results: MD().mockRAGResults
        };
      }
      return requestJSON('/recommend_jobs', { resumeJSON, topK: topK || 3 });
    },

    /* ---------- 6. 简历优化（一次性） ---------- */
    async optimizeResume(resumeMD, style) {
      if (CFG.mock) {
        await delay(1600);
        const md = MD().mockOptimizedMD[style] || MD().mockOptimizedMD.bigtech;
        return { style, optimizedMD: md };
      }
      return requestJSON('/optimize_resume', { resumeMD, style });
    },

    /* =========================================================
     * SSE 流式接口
     * ========================================================= */

    /** 流式搜索：边出 query / 边出 job */
    streamSearchJobs(payload, handlers) {
      if (CFG.mock) return mockSearchSSE(payload, handlers);
      return sseStream('/stream/search_jobs', payload, handlers);
    },

    /** 流式 RAG：4 阶段 + Top-K 推荐 */
    streamRecommendJobs(payload, handlers) {
      if (CFG.mock) return mockRecommendSSE(payload, handlers);
      return sseStream('/stream/recommend_jobs', payload, handlers);
    },

    /** 流式优化：token-by-token 输出 */
    streamOptimizeResume(payload, handlers) {
      if (CFG.mock) return mockOptimizeSSE(payload, handlers);
      return sseStream('/stream/optimize_resume', payload, handlers);
    },

    /* 暴露 APIError，方便上层 instanceof 判断 */
    APIError
  };

  /* =========================================================
   * Mock SSE 序列生成
   * ========================================================= */
  function mockSearchSSE(payload, handlers) {
    const queries = [
      '大模型 应用 工程师 上海',
      'LLM Agent 算法工程师',
      'RAG 检索增强 Milvus 工程师',
      '推荐系统 算法 AUC 上海/杭州',
      'Qwen 对齐 SFT DPO'
    ];
    const jobs = MD().mockJobs;
    const events = [
      { delay: 200, event: 'stage',   data: { stage: 'profile', label: '读取简历画像', status: 'running' } },
      { delay: 350, event: 'thought', data: { text: '加载简历 JSON · 提取求职方向 / 期望城市' } },
      { delay: 350, event: 'thought', data: { text: '生成候选人 tag 向量' } },
      { delay: 200, event: 'stage',   data: { stage: 'profile', label: '读取简历画像', status: 'done' } },

      { delay: 200, event: 'stage',   data: { stage: 'query',   label: '生成 5 组检索 Query', status: 'running' } },
      ...queries.map((q) => ({ delay: 220, event: 'query', data: { queries: [q] } })),
      { delay: 100, event: 'stage',   data: { stage: 'query',   label: '生成 5 组检索 Query', status: 'done' } },

      { delay: 200, event: 'tool',    data: { name: 'searchAPI.batch', params: { queries, topK: 10, region: 'CN' }, status: 'running' } },
      { delay: 800, event: 'tool',    data: { name: 'searchAPI.batch', params: { queries, topK: 10, region: 'CN' }, result: { totalHits: 87, dedupedCount: 23, latencyMs: 820 }, status: 'ok' } },

      { delay: 200, event: 'stage',   data: { stage: 'rerank',  label: '过滤 & 排序', status: 'running' } },
      { delay: 350, event: 'thought', data: { text: '去重 / 过滤重复公司 → 按简历画像计算匹配度' } },
      { delay: 200, event: 'stage',   data: { stage: 'rerank',  label: '过滤 & 排序', status: 'done' } },

      ...jobs.map((j) => ({ delay: 280, event: 'job', data: j })),

      { delay: 100, event: 'result',  data: { total: jobs.length, queries } },
      { delay: 50,  event: 'done',    data: {} }
    ];
    return mockStream(events, handlers);
  }

  function mockRecommendSSE(payload, handlers) {
    const recs = MD().mockRAGResults;
    const events = [
      { delay: 200, event: 'stage', data: { stage: 'crawl',   label: 'browser-use 抓取', status: 'running' } },
      { delay: 600, event: 'tool',  data: { name: 'browser_use.scrape', params: { count: 6 }, result: { pages: 6, latencyMs: 1340 }, status: 'ok' } },
      { delay: 100, event: 'stage', data: { stage: 'crawl',   label: 'browser-use 抓取', status: 'done' } },

      { delay: 200, event: 'stage', data: { stage: 'embed',   label: '切片 & Embedding', status: 'running' } },
      { delay: 600, event: 'tool',  data: { name: 'embed', params: { model: 'bge-m3', chunks: 142 }, result: { vectors: 142, dim: 1024, latencyMs: 890 }, status: 'ok' } },
      { delay: 100, event: 'stage', data: { stage: 'embed',   label: '切片 & Embedding', status: 'done' } },

      { delay: 200, event: 'stage', data: { stage: 'query',   label: '向量检索 Top-K', status: 'running' } },
      { delay: 600, event: 'tool',  data: { name: 'milvus.query', params: { topK: 5, metric: 'cosine' }, result: { hits: 5, latencyMs: 38 }, status: 'ok' } },
      { delay: 100, event: 'stage', data: { stage: 'query',   label: '向量检索 Top-K', status: 'done' } },

      { delay: 200, event: 'stage', data: { stage: 'reason',  label: 'LLM 生成匹配理由', status: 'running' } },
      { delay: 350, event: 'thought', data: { text: '拼接 Top-K JD 片段 → 与简历做逐字段对齐' } },
      { delay: 350, event: 'thought', data: { text: '生成命中点 / 差距 / 改进建议' } },
      ...recs.map((r) => ({ delay: 500, event: 'recommendation', data: r })),
      { delay: 100, event: 'stage', data: { stage: 'reason',  label: 'LLM 生成匹配理由', status: 'done' } },

      { delay: 100, event: 'result', data: { total: recs.length } },
      { delay: 50,  event: 'done',   data: {} }
    ];
    return mockStream(events, handlers);
  }

  function mockOptimizeSSE(payload, handlers) {
    const md = MD().mockOptimizedMD[payload?.style] || MD().mockOptimizedMD.bigtech;
    // 把 md 切成 chunks 模拟 token 级流
    const tokens = md.match(/[\s\S]{1,12}/g) || [md];
    const events = [
      { delay: 200, event: 'stage',   data: { stage: 'align',  label: '目标岗位画像对齐', status: 'running' } },
      { delay: 350, event: 'thought', data: { text: '关键词 / 硬技能注入 → 量化数据 & 成果强化' } },
      { delay: 200, event: 'stage',   data: { stage: 'align',  label: '目标岗位画像对齐', status: 'done' } },

      { delay: 200, event: 'tool',    data: { name: 'llm.generate', params: { model: 'Qwen2-72B-Instruct', style: payload?.style, temperature: 0.55 }, status: 'running' } },
      ...tokens.map((t) => ({ delay: 18, event: 'token', data: { delta: t } })),
      { delay: 100, event: 'tool',    data: { name: 'llm.generate', params: { model: 'Qwen2-72B-Instruct', style: payload?.style, temperature: 0.55 }, result: { tokensIn: 940, tokensOut: 1520, latencyMs: 1860 }, status: 'ok' } },

      { delay: 100, event: 'result',  data: { style: payload?.style, optimizedMD: md } },
      { delay: 50,  event: 'done',    data: {} }
    ];
    return mockStream(events, handlers);
  }

  root.JobPilotAPI = API;
})(window);
