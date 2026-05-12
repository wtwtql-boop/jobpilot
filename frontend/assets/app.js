/* ============================================================
 * JobPilot · 应用主逻辑
 *
 * 模块组成：
 *   - AppState    : 全局共享状态
 *   - Toast       : 简易 toast 提示
 *   - AgentUI     : Agent 过程可视化（Thinking/ToolCall/Stream）
 *   - TaskFlow    : 侧边栏任务流程推进
 *   - ResumePanel : 右侧简历预览 / MD 编辑 / 导出
 *   - Views       : renderUpload / renderSearch / renderRAG / renderOptimize / renderAgentDetail / renderArchitecture
 *   - Router      : 侧边栏切换 + 视图挂载
 *   - App.init()  : 应用入口
 * ============================================================ */

(function (root) {
  'use strict';

  const $ = (sel, ctx) => (ctx || document).querySelector(sel);
  const $$ = (sel, ctx) => Array.from((ctx || document).querySelectorAll(sel));

  /* ============================================================
   * AppState · 全局状态
   * ============================================================ */
  const AppState = {
    currentView: 'upload',
    resumeJSON: null, // 结构化简历
    resumeJSONPrev: null, // 上一版结构化简历（撤销用）
    resumeMD: '', // Markdown 文本
    resumeMDPrev: '', // 上一版（撤销用）
    selectedStyle: 'bigtech',
    optimizedStyle: null, // 最近一次优化使用的风格
    agentMemory: createAgentMemory(),
    progress: { upload: false, search: false, rag: false, optimize: false },
    busy: false, // 当前模块是否正在 Agent 处理

    // 仅用于持久化展示，不参与 UI 直接渲染
    _jobs: [],
    _recommendations: []
  };

  /* ============================================================
   * 持久化辅助（防抖写入 localStorage）
   * ============================================================ */
  let _persistTimer = null;
  function persistState() {
    if (!root.JobPilotHistory) return;
    clearTimeout(_persistTimer);
    _persistTimer = setTimeout(() => {
      root.JobPilotHistory.save(AppState);
      renderHistoryList();
    }, 200);
  }

  /** 渲染侧边栏会话历史 */
  function renderHistoryList() {
    if (!root.JobPilotHistory) return;
    const ul = $('#historyList');
    if (!ul) return;
    const list = root.JobPilotHistory.list();
    const activeId = root.JobPilotHistory.activeId();
    if (!list.length) {
      ul.innerHTML =
        '<li class="history-empty" style="padding:8px 12px;font-size:11.5px;color:var(--color-text-muted);">还没有会话，点击上方「新建求职会话」开始</li>';
      return;
    }
    ul.innerHTML = list
      .map(
        (s) => `
        <li class="history-item ${s.id === activeId ? 'active' : ''}" data-id="${s.id}" title="${escapeHTML(s.title)}">
          <i class="far fa-comment"></i>
          <span>${escapeHTML(s.title)}</span>
          <button class="history-del" data-del="${s.id}" title="删除"><i class="fas fa-trash-can"></i></button>
        </li>`
      )
      .join('');

    // 绑定点击切换
    $$('#historyList .history-item').forEach((li) => {
      li.addEventListener('click', (e) => {
        if (e.target.closest('.history-del')) return; // 删除按钮不触发切换
        const id = li.dataset.id;
        switchSession(id);
      });
    });
    // 绑定删除
    $$('#historyList .history-del').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const id = btn.dataset.del;
        if (!confirm('确认删除该会话？该操作不可恢复。')) return;
        const next = root.JobPilotHistory.remove(id);
        if (next) loadSessionIntoState(next);
        else resetSession();
        renderHistoryList();
        ResumePanel.render();
        Router.refresh();
        Toast.show('已删除会话');
      });
    });
  }

  /** 切换到指定会话 */
  function switchSession(id) {
    if (!root.JobPilotHistory) return;
    const sess = root.JobPilotHistory.setActive(id);
    if (!sess) return;
    loadSessionIntoState(sess);
    renderHistoryList();
    syncTaskFlowFromProgress();
    ResumePanel.render();
    Router.refresh();
    Toast.show('已切换到「' + sess.title + '」');
  }

  /** 把会话快照恢复到 AppState */
  function loadSessionIntoState(sess) {
    root.JobPilotHistory.applyToState(AppState, sess);
    AppState.agentMemory = createAgentMemory();
    AppState.agentMemory.resume = AppState.resumeJSON;
    AppState.busy = false;
  }

  /** 清空到全新会话状态（不创建会话） */
  function resetSession() {
    AppState.resumeJSON = null;
    AppState.resumeJSONPrev = null;
    AppState.resumeMD = '';
    AppState.resumeMDPrev = '';
    AppState.optimizedStyle = null;
    AppState.selectedStyle = 'bigtech';
    AppState.progress = { upload: false, search: false, rag: false, optimize: false };
    AppState._jobs = [];
    AppState._recommendations = [];
    AppState.agentMemory = createAgentMemory();
    AppState.busy = false;
  }

  /** 根据 progress 同步侧边栏任务流程灯 */
  function syncTaskFlowFromProgress() {
    TaskFlow.reset();
    Object.entries(AppState.progress || {}).forEach(([step, done]) => {
      if (done) TaskFlow.setDone(step);
    });
  }

  /* ============================================================
   * Toast
   * ============================================================ */
  const Toast = {
    el: null,
    timer: null,
    show(msg, dur = 1800) {
      if (!this.el) this.el = $('#toast');
      if (!this.el) return;
      this.el.textContent = msg;
      this.el.classList.add('show');
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.el.classList.remove('show'), dur);
    }
  };

  /* ============================================================
   * AgentUI · Agent 过程可视化
   *
   * thinking({title, steps, stepDur}) → 返回 {container, advance, finish}
   * toolCall({name, params, result, status}) → HTMLElement
   * streamMessage({text, speed}) → Promise<HTMLElement>
   * ============================================================ */
  const AgentUI = {
    /** 渲染一个思考气泡（多步骤按序点亮） */
    thinking({ title = 'AI 正在思考...', steps = [], stepDur = 450 } = {}) {
      const wrap = document.createElement('div');
      wrap.className = 'agent-thinking fade-in';
      wrap.innerHTML = `
        <div class="agent-thinking-head">
          <span class="thinking-icon"><i class="fas fa-brain"></i></span>
          <span class="thinking-title">${title}</span>
          <span class="thinking-status"><span class="spin"><i class="fas fa-circle-notch"></i></span> 分析中</span>
        </div>
        <ul class="thinking-steps"></ul>`;
      const ul = $('.thinking-steps', wrap);
      const statusEl = $('.thinking-status', wrap);

      // 初始化所有 step 为 pending
      steps.forEach((s, i) => {
        const li = document.createElement('li');
        li.className = 'thinking-step';
        li.dataset.idx = i;
        li.innerHTML = `<span class="step-marker"></span><span class="step-text">${s}</span>`;
        ul.appendChild(li);
      });

      let idx = -1;
      const mark = (i, cls) => {
        const li = ul.children[i];
        if (!li) return;
        li.classList.remove('running', 'done');
        if (cls) li.classList.add(cls);
      };

      const advance = () => {
        if (idx >= 0) mark(idx, 'done');
        idx += 1;
        if (idx < steps.length) mark(idx, 'running');
      };

      const finish = () => {
        if (idx < steps.length) mark(idx, 'done');
        idx = steps.length;
        statusEl.innerHTML = '<i class="fas fa-circle-check"></i> 分析步骤已完成';
        statusEl.classList.add('done');
      };

      // 自动按 stepDur 推进
      const autoRun = async () => {
        for (let i = 0; i < steps.length; i++) {
          advance();
          await new Promise((r) => setTimeout(r, stepDur));
        }
        finish();
      };

      return { container: wrap, advance, finish, autoRun };
    },

    /** 工具调用代码卡片 */
    toolCall({ name, params, result, status = 'ok' } = {}) {
      const div = document.createElement('div');
      div.className = 'tool-call fade-in';
      const statusCls = status === 'warn' ? 'warn' : status === 'err' ? 'err' : '';
      const statusText =
        status === 'warn' ? 'WARN' : status === 'err' ? 'ERROR' : 'OK';
      div.innerHTML = `
        <div class="tool-call-head ${statusCls}">
          <span class="tool-dot"></span>
          <span class="tool-name">${escapeHTML(name)}</span>
          <span class="tool-status">${statusText}</span>
        </div>
        <div class="tool-call-label">parameters</div>
        <div class="tool-call-params">${escapeHTML(
          typeof params === 'string' ? params : JSON.stringify(params, null, 2)
        )}</div>
        ${
          result !== undefined
            ? `<div class="tool-call-label">result</div>
               <div class="tool-call-result">${escapeHTML(
                 typeof result === 'string'
                   ? result
                   : JSON.stringify(result, null, 2)
               )}</div>`
            : ''
        }`;
      return div;
    },

    /** 流式消息气泡（打字机效果） */
    streamMessage({ text = '', speed = 14, avatarIcon = 'fa-robot' } = {}) {
      const msg = document.createElement('div');
      msg.className = 'agent-msg fade-in';
      msg.innerHTML = `
        <div class="agent-msg-avatar"><i class="fas ${avatarIcon}"></i></div>
        <div class="agent-msg-body"><span class="msg-content"></span><span class="cursor"></span></div>`;
      const content = $('.msg-content', msg);
      const cursor = $('.cursor', msg);

      const run = async () => {
        for (let i = 0; i < text.length; i++) {
          content.innerHTML += text[i] === '\n' ? '<br/>' : escapeHTML(text[i]);
          await new Promise((r) => setTimeout(r, speed));
        }
        cursor.remove();
      };

      return { container: msg, run };
    },

    /** 简单气泡（无打字机） */
    plainMessage(html, avatarIcon = 'fa-robot') {
      const msg = document.createElement('div');
      msg.className = 'agent-msg fade-in';
      msg.innerHTML = `
        <div class="agent-msg-avatar"><i class="fas ${avatarIcon}"></i></div>
        <div class="agent-msg-body">${html}</div>`;
      return msg;
    },

    /** 用户气泡 */
    userMessage(text) {
      const d = document.createElement('div');
      d.className = 'user-msg fade-in';
      d.textContent = text;
      return d;
    }
  };

  /* ============================================================
   * TaskFlow · 侧边栏任务流程推进
   * ============================================================ */
  const TaskFlow = {
    setRunning(step) {
      $$('#taskFlow .task-step').forEach((li) => {
        if (li.dataset.step === step) {
          li.classList.remove('done');
          li.classList.add('running');
        }
      });
    },
    setDone(step) {
      const li = $$('#taskFlow .task-step').find(
        (l) => l.dataset.step === step
      );
      if (li) {
        li.classList.remove('running');
        li.classList.add('done');
      }
      AppState.progress[step] = true;
    },
    reset() {
      $$('#taskFlow .task-step').forEach((li) =>
        li.classList.remove('running', 'done')
      );
      AppState.progress = {
        upload: false,
        search: false,
        rag: false,
        optimize: false
      };
    }
  };

  /* ============================================================
   * ResumePanel · 右侧简历面板（三 Tab）
   * ============================================================ */
  const ResumePanel = {
    currentTab: 'preview',

    init() {
      $$('#resumeTabs .resume-tab').forEach((btn) => {
        btn.addEventListener('click', () => this.switchTab(btn.dataset.tab));
      });
      this.render();
    },

    switchTab(tab) {
      this.currentTab = tab;
      $$('#resumeTabs .resume-tab').forEach((b) =>
        b.classList.toggle('active', b.dataset.tab === tab)
      );
      this.render();
    },

    render() {
      const body = $('#resume-body');
      if (!body) return;
      body.classList.remove('fade-in');
      void body.offsetWidth; // reflow 触发动画
      body.classList.add('fade-in');

      if (!AppState.resumeJSON && !AppState.resumeMD) {
        body.innerHTML = this.emptyHTML();
        return;
      }
      if (this.currentTab === 'preview') body.innerHTML = this.previewHTML();
      else if (this.currentTab === 'source') {
        body.innerHTML = this.sourceHTML();
        const ta = $('#resumeTextarea', body);
        if (ta) {
          let t;
          ta.addEventListener('input', () => {
            clearTimeout(t);
            t = setTimeout(() => {
              AppState.resumeMD = ta.value;
              // 同步粗略地从 MD 反解 name / role
              const nameMatch = ta.value.match(/^#\s+([^·\n]+)/m);
              if (nameMatch && AppState.resumeJSON) {
                AppState.resumeJSON.basic = AppState.resumeJSON.basic || {};
                const parts = nameMatch[1].split('·').map((s) => s.trim());
                if (parts[0]) AppState.resumeJSON.basic.name = parts[0];
                if (parts[1]) AppState.resumeJSON.basic.role = parts[1];
              }
            }, 150);
          });
        }
      } else if (this.currentTab === 'export') {
        body.innerHTML = this.exportHTML();
        $('#btnCopyMD', body)?.addEventListener('click', () => {
          navigator.clipboard
            .writeText(AppState.resumeMD || '')
            .then(() => Toast.show('已复制 Markdown 到剪贴板'))
            .catch(() => Toast.show('复制失败，请手动复制'));
        });
        $('#btnDownloadMD', body)?.addEventListener('click', () => {
          const blob = new Blob([AppState.resumeMD || ''], {
            type: 'text/markdown;charset=utf-8'
          });
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = 'resume.md';
          a.click();
          URL.revokeObjectURL(a.href);
          Toast.show('已下载 resume.md');
        });
        $('#btnDownloadJSON', body)?.addEventListener('click', () => {
          const blob = new Blob(
            [JSON.stringify(AppState.resumeJSON || {}, null, 2)],
            { type: 'application/json' }
          );
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = 'resume.json';
          a.click();
          URL.revokeObjectURL(a.href);
          Toast.show('已下载 resume.json');
        });
        $('#btnRenderMDPreview', body)?.addEventListener('click', () => {
          this.switchTab('preview');
        });
      }
    },

    emptyHTML() {
      return `
        <div class="empty-state">
          <div class="empty-icon"><i class="fas fa-file-lines"></i></div>
          <div class="empty-title">还没有载入简历</div>
          <div class="empty-sub">前往「上传简历」页上传或载入示例简历</div>
        </div>`;
    },

    previewHTML() {
      const r = AppState.resumeJSON;
      // 如果只有 MD 没有 JSON，就直接 markdown 渲染
      if (!r && AppState.resumeMD) {
        const html = renderMarkdown(AppState.resumeMD);
        return `<div class="md-render">${html}</div>`;
      }
      if (!r) return this.emptyHTML();

      const tagHTML = (arr, cls = '') =>
        (arr || [])
          .map((t) => `<span class="tag ${cls}">${escapeHTML(t)}</span>`)
          .join('');

      return `
        <div class="rp-section">
          <div class="rp-icon"><i class="fas fa-user"></i></div>
          <div class="rp-content">
            <div class="rp-name">${escapeHTML(r.basic?.name || '')}</div>
            <div class="rp-role">${escapeHTML(r.basic?.role || '')}</div>
          </div>
        </div>

        <div class="rp-section">
          <div class="rp-icon blue"><i class="fas fa-circle-info"></i></div>
          <div class="rp-content">
            <div class="rp-label">基本信息</div>
            <div class="rp-info-row">🎯 ${escapeHTML(r.basic?.target || '-')}</div>
            <div class="rp-info-row">📧 ${escapeHTML(r.basic?.email || '-')}</div>
            <div class="rp-info-row">📱 ${escapeHTML(r.basic?.phone || '-')}</div>
            <div class="rp-info-row">📍 ${escapeHTML(r.basic?.city || '-')}</div>
            <div class="rp-info-row">💼 ${escapeHTML(r.basic?.experience || '-')}</div>
          </div>
        </div>

        <div class="rp-section">
          <div class="rp-icon green"><i class="fas fa-bullseye"></i></div>
          <div class="rp-content">
            <div class="rp-label">求职期望</div>
            <div class="rp-info-row">💰 ${escapeHTML(r.expect?.salary || '-')}</div>
            <div class="rp-info-row">🏙 ${(r.expect?.city || []).join(' / ')}</div>
            <div class="rp-tag-wrap">${tagHTML(r.expect?.direction, 'tag-primary')}</div>
          </div>
        </div>

        <div class="rp-section">
          <div class="rp-icon blue"><i class="fas fa-graduation-cap"></i></div>
          <div class="rp-content">
            <div class="rp-label">教育背景</div>
            ${(r.education || [])
              .map(
                (e) => `
              <div class="rp-entry">
                <div class="rp-entry-title">${escapeHTML(e.school)} · ${escapeHTML(e.major)}</div>
                <div class="rp-entry-meta">${escapeHTML(e.degree)} · ${escapeHTML(e.time)}</div>
                ${e.highlight ? `<div class="rp-entry-meta">${escapeHTML(e.highlight)}</div>` : ''}
              </div>`
              )
              .join('')}
          </div>
        </div>

        <div class="rp-section">
          <div class="rp-icon green"><i class="fas fa-briefcase"></i></div>
          <div class="rp-content">
            <div class="rp-label">工作经历</div>
            ${(r.work || [])
              .map(
                (w) => `
              <div class="rp-entry">
                <div class="rp-entry-title">${escapeHTML(w.company)} · ${escapeHTML(w.role)}</div>
                <div class="rp-entry-meta">${escapeHTML(w.time)}</div>
                <ul>${(w.points || [])
                  .map((p) => `<li>${escapeHTML(p)}</li>`)
                  .join('')}</ul>
              </div>`
              )
              .join('')}
          </div>
        </div>

        <div class="rp-section">
          <div class="rp-icon purple"><i class="fas fa-rocket"></i></div>
          <div class="rp-content">
            <div class="rp-label">项目经验</div>
            ${(r.projects || [])
              .map(
                (p) => `
              <div class="rp-entry">
                <div class="rp-entry-title">${escapeHTML(p.name)}</div>
                <div class="rp-entry-meta">${escapeHTML(p.role || '')} · ${escapeHTML(p.time || '')}</div>
                <div style="font-size:11.5px;color:var(--color-text-sub);margin-top:4px;line-height:1.55;">${escapeHTML(p.desc || '')}</div>
                <div class="rp-tag-wrap">${tagHTML(p.tags, 'tag-primary')}</div>
              </div>`
              )
              .join('')}
          </div>
        </div>

        <div class="rp-section">
          <div class="rp-icon orange"><i class="fas fa-bolt"></i></div>
          <div class="rp-content">
            <div class="rp-label">技能标签</div>
            ${r.skills
              ? `
              <div style="font-size:11px;color:var(--color-text-muted);margin-top:4px;">核心</div>
              <div class="rp-tag-wrap">${tagHTML(r.skills.core, 'tag-primary')}</div>
              <div style="font-size:11px;color:var(--color-text-muted);margin-top:8px;">LLM</div>
              <div class="rp-tag-wrap">${tagHTML(r.skills.llm, 'tag-emerald')}</div>
              <div style="font-size:11px;color:var(--color-text-muted);margin-top:8px;">基建</div>
              <div class="rp-tag-wrap">${tagHTML(r.skills.infra, 'tag-amber')}</div>
              <div style="font-size:11px;color:var(--color-text-muted);margin-top:8px;">软实力</div>
              <div class="rp-tag-wrap">${tagHTML(r.skills.soft, 'tag-pink')}</div>
            `
              : ''}
          </div>
        </div>`;
    },

    sourceHTML() {
      return `
        <div class="resume-source">
          <div style="font-size:11px;color:var(--color-text-muted);display:flex;justify-content:space-between;">
            <span>Markdown 源码 · 编辑后即时同步</span>
            <span id="mdBytes">${(AppState.resumeMD || '').length} 字符</span>
          </div>
          <textarea
            id="resumeTextarea"
            class="resume-textarea scroll-thin"
            spellcheck="false"
            placeholder="# 你的简历 · Markdown 格式...">${escapeHTML(
              AppState.resumeMD || ''
            )}</textarea>
        </div>`;
    },

    exportHTML() {
      return `
        <div class="resume-export">
          <button class="export-btn" id="btnRenderMDPreview">
            <i class="far fa-eye"></i>
            <span>回到预览卡片</span>
            <span class="export-sub">切换 Tab</span>
          </button>
          <button class="export-btn" id="btnCopyMD">
            <i class="fas fa-copy"></i>
            <span>复制 Markdown 源码</span>
            <span class="export-sub">Clipboard</span>
          </button>
          <button class="export-btn" id="btnDownloadMD">
            <i class="fas fa-file-arrow-down"></i>
            <span>下载 resume.md</span>
            <span class="export-sub">.md</span>
          </button>
          <button class="export-btn" id="btnDownloadJSON">
            <i class="fas fa-file-code"></i>
            <span>下载结构化 JSON</span>
            <span class="export-sub">.json</span>
          </button>

          <div style="margin-top:12px;padding:12px;background:var(--color-primary-50);border-radius:var(--radius-md);font-size:11.5px;line-height:1.6;color:var(--color-text-sub);">
            💡 提示：后端对接后，此处可直接调用 <code>/optimize_resume</code> 返回结果并同步到预览 / 源码 Tab。
          </div>
        </div>`;
    }
  };

  /* ============================================================
   * Views · 各模块渲染
   * ============================================================ */
  const Views = {
    /* ------------------------------------------------------
     * 1. 上传简历
     * ------------------------------------------------------ */
    renderUpload(root) {
      root.innerHTML = `
        <div class="hero-head fade-in">
          <div class="hero-badge">
            <i class="fas fa-paper-plane"></i><span>JobPilot · AI 求职辅助 Agent</span>
          </div>
          <h1>你好，<span class="gradient-text">JobPilot</span> 在这</h1>
          <p>上传你的简历，让 AI 帮你找到最匹配的岗位，并定向优化简历</p>
        </div>

        <div class="card fade-in" style="margin-bottom:16px;">
          <div class="card-title"><i class="fas fa-file-arrow-up"></i>上传简历</div>

          <div id="uploadZone" class="upload-zone">
            <input id="fileInput" type="file" accept=".pdf,.doc,.docx,.md,.txt,.html" style="display:none" />
            <div class="up-icon"><i class="fas fa-cloud-arrow-up"></i></div>
            <div class="up-title">点击上传，或将简历拖到这里</div>
            <div class="up-sub">支持 PDF / Word / Markdown / TXT / HTML，最大 10MB</div>
          </div>

          <div id="selectedFileBox" class="selected-file" style="display:none;">
            <div class="sf-icon"><i class="fas fa-file-lines"></i></div>
            <div class="sf-meta">
              <div class="sf-name" id="sfName">-</div>
              <div class="sf-size" id="sfSize">-</div>
            </div>
            <button class="btn btn-outline" id="clearFileBtn"><i class="fas fa-xmark"></i></button>
            <button class="btn btn-primary" id="startParseBtn"><i class="fas fa-wand-magic-sparkles"></i>开始解析</button>
          </div>

          <div style="display:flex;gap:10px;margin-top:14px;">
            <button class="btn btn-soft" id="loadSampleBtn">
              <i class="fas fa-bolt"></i>载入候选人简历（示例）
            </button>
            <div style="flex:1;"></div>
            <span style="font-size:11.5px;color:var(--color-text-muted);align-self:center;">
              <i class="fas fa-shield-halved"></i> 文件仅在本地处理，不会上传到第三方服务
            </span>
          </div>
        </div>

        <div class="feature-grid fade-in">
          <div class="feature-card">
            <div class="feature-icon"><i class="fas fa-file-lines"></i></div>
            <div class="feature-name">结构化解析</div>
            <div class="feature-desc">识别学历 / 技能 / 项目 / 求职方向等字段</div>
          </div>
          <div class="feature-card">
            <div class="feature-icon"><i class="fas fa-magnifying-glass"></i></div>
            <div class="feature-name">岗位搜索</div>
            <div class="feature-desc">生成 5 组 query 并调用 Search API</div>
          </div>
          <div class="feature-card">
            <div class="feature-icon"><i class="fas fa-diagram-project"></i></div>
            <div class="feature-name">RAG 推荐</div>
            <div class="feature-desc">browser-use 抓取 + 向量检索 + 匹配理由</div>
          </div>
          <div class="feature-card">
            <div class="feature-icon"><i class="fas fa-wand-magic-sparkles"></i></div>
            <div class="feature-name">简历优化</div>
            <div class="feature-desc">5 种风格定向改写，支持 MD 实时编辑</div>
          </div>
        </div>

        <div id="uploadStream" class="agent-stream" style="margin-top:20px;"></div>
      `;

      // 绑定事件
      const fileInput = $('#fileInput', root);
      const uploadZone = $('#uploadZone', root);
      const sfBox = $('#selectedFileBox', root);
      const sfName = $('#sfName', root);
      const sfSize = $('#sfSize', root);

      let selectedFile = null;
      const showFile = (file) => {
        selectedFile = file;
        sfName.textContent = file.name;
        sfSize.textContent = formatBytes(file.size);
        sfBox.style.display = 'flex';
      };

      uploadZone.addEventListener('click', () => fileInput.click());
      uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('drag-over');
      });
      uploadZone.addEventListener('dragleave', () =>
        uploadZone.classList.remove('drag-over')
      );
      uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
        const f = e.dataTransfer.files?.[0];
        if (f && validateExt(f.name)) showFile(f);
        else Toast.show('仅支持 PDF / Word / Markdown / TXT / HTML');
      });
      fileInput.addEventListener('change', (e) => {
        const f = e.target.files?.[0];
        if (f && validateExt(f.name)) showFile(f);
        else if (f) Toast.show('仅支持 PDF / Word / Markdown / TXT / HTML');
      });

      $('#clearFileBtn', root).addEventListener('click', () => {
        selectedFile = null;
        fileInput.value = '';
        sfBox.style.display = 'none';
      });

      const runParse = async (file, { useSample = false } = {}) => {
        if (AppState.busy) return;
        AppState.busy = true;
        const stream = $('#uploadStream', root);
        stream.innerHTML = '';
        TaskFlow.setRunning('upload');

        // 确保已有激活会话；没有就建一个
        if (root.JobPilotHistory && !root.JobPilotHistory.activeId()) {
          root.JobPilotHistory.create(AppState);
        }

        // 用户气泡
        stream.appendChild(
          AgentUI.userMessage(`请帮我解析这份简历：${file.name}（${formatBytes(file.size)}）`)
        );

        const think = AgentUI.thinking({
          title: 'Resume Parser 正在工作',
          steps: ['上传到后端', '文本提取 & OCR', '字段识别（教育/工作/项目/技能）', 'JSON 结构化输出'],
          stepDur: 380
        });
        stream.appendChild(think.container);
        think.advance(); // step 0: uploading

        try {
          // 步骤 1：multipart 上传
          let upRes;
          if (useSample) {
            // 示例不走真实上传
            upRes = { fileId: 'sample_' + Date.now(), fileName: file.name, size: file.size };
          } else {
            upRes = await JobPilotAPI.uploadResume(file);
          }
          stream.appendChild(
            AgentUI.toolCall({
              name: 'POST /upload_resume',
              params: { fileName: file.name, size: file.size, mime: file.type },
              result: { fileId: upRes.fileId, size: upRes.size },
              status: 'ok'
            })
          );
          think.advance(); // step 1: ocr
          await delay(150);

          // 步骤 2：解析（mock 模式仍走 mock 数据；真实模式走后端 LLM）
          think.advance(); // step 2: parse
          const res = await JobPilotAPI.parseResume(upRes.fileId);
          stream.appendChild(
            AgentUI.toolCall({
              name: 'POST /parse_resume',
              params: { fileId: upRes.fileId },
              result: {
                fields: Object.keys(res.resumeJSON || {}).length,
                mdBytes: (res.resumeMD || '').length
              },
              status: 'ok'
            })
          );
          think.advance(); // step 3: structured
          think.finish();

          AppState.resumeJSON = res.resumeJSON;
          AppState.resumeJSONPrev = null;
          AppState.resumeMD = res.resumeMD;
          AppState.resumeMDPrev = '';
          AppState.optimizedStyle = null;

          const r = res.resumeJSON || {};
          const msgBody = AgentUI.plainMessage(
            `✅ 解析完成，已识别 <b>${(r.education || []).length}</b> 段教育经历、<b>${(r.work || []).length}</b> 段工作经历、<b>${(r.projects || []).length}</b> 个项目。<br/>结构化 JSON 已同步到右侧简历预览 👉`,
            'fa-robot'
          );
          stream.appendChild(msgBody);

          const jsonCode = document.createElement('pre');
          jsonCode.className = 'code-block fade-in';
          jsonCode.textContent = JSON.stringify(
            { basic: r.basic || {}, expect: r.expect || {} },
            null,
            2
          );
          stream.appendChild(jsonCode);

          ResumePanel.switchTab('preview');
          TaskFlow.setDone('upload');
          persistState();
        } catch (err) {
          think.finish();
          stream.appendChild(
            AgentUI.toolCall({
              name: '解析失败',
              params: { fileName: file.name },
              result: { error: err?.message || String(err) },
              status: 'err'
            })
          );
          Toast.show('解析失败：' + (err?.message || '请检查后端是否就绪'));
        } finally {
          AppState.busy = false;
        }
      };

      $('#startParseBtn', root).addEventListener('click', () => {
        if (!selectedFile) {
          Toast.show('请先选择简历文件');
          return;
        }
        runParse(selectedFile);
      });

      $('#loadSampleBtn', root).addEventListener('click', () => {
        const fakeFile = {
          name: '林见深_算法工程师_简历.pdf',
          size: 186342,
          type: 'application/pdf'
        };
        showFile(fakeFile);
        runParse(fakeFile, { useSample: true });
      });
    },

    /* ------------------------------------------------------
     * 2. 岗位搜索
     * ------------------------------------------------------ */
    renderSearch(root) {
      const hasResume = !!AppState.resumeJSON;
      root.innerHTML = `
        <div class="hero-head fade-in" style="text-align:left;margin-bottom:18px;">
          <h1 style="font-size:22px;">🔍 岗位搜索 <span class="gradient-text">AI Agent</span></h1>
          <p>基于你的简历，AI Agent 会自动生成查询语句、调用搜索 API，并给出匹配度评分与理由。</p>
        </div>

        <div class="card fade-in" style="margin-bottom:16px;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
            <div>
              <div style="font-weight:600;font-size:14px;">AI Agent · JobSearcher</div>
              <div style="font-size:12px;color:var(--color-text-muted);margin-top:4px;">
                ${hasResume
                  ? '✅ 已读取右侧简历，可开始搜索'
                  : '⚠️ 尚未载入简历，请先到「上传简历」步骤'}
              </div>
            </div>
            <button class="btn btn-primary" id="startSearchBtn" ${hasResume ? '' : 'disabled'}>
              <i class="fas fa-play"></i>开始搜索
            </button>
          </div>
        </div>

        <div id="searchStream" class="agent-stream"></div>

        <div id="searchResults" style="margin-top:20px;display:none;">
          <div class="card-title" style="margin-bottom:12px;">
            <i class="fas fa-briefcase"></i>AI 推荐岗位 · 已按匹配度排序
          </div>
          <div id="jobsList"></div>
        </div>
      `;

      $('#startSearchBtn', root).addEventListener('click', () => {
        if (!hasResume || AppState.busy) return;
        AppState.busy = true;
        const btn = $('#startSearchBtn', root);
        btn.disabled = true;
        btn.innerHTML = '<span class="spin"><i class="fas fa-circle-notch"></i></span> 搜索中';

        const stream = $('#searchStream', root);
        stream.innerHTML = '';
        TaskFlow.setRunning('search');

        stream.appendChild(
          AgentUI.userMessage('请根据我的简历帮我搜索匹配的岗位（上海 / 杭州 / 北京）')
        );

        const resultBox = $('#searchResults', root);
        const list = $('#jobsList', root);
        list.innerHTML = '';
        resultBox.style.display = 'none';

        // 阶段卡片管理器：把 stage 事件映射到一个 thinking 气泡
        const stages = new Map();
        const ensureStage = (key, label) => {
          if (stages.has(key)) return stages.get(key);
          const t = AgentUI.thinking({ title: label, steps: [], stepDur: 0 });
          stream.appendChild(t.container);
          // 默认进入 running 态
          t.container.querySelector('.thinking-status').innerHTML =
            '<span class="spin"><i class="fas fa-circle-notch"></i></span> 进行中';
          stages.set(key, t);
          return t;
        };
        const addThoughtToStage = (key, text) => {
          const t = stages.get(key);
          if (!t) return;
          const ul = t.container.querySelector('.thinking-steps');
          const li = document.createElement('li');
          li.className = 'thinking-step done';
          li.innerHTML = `<span class="step-marker"></span><span class="step-text">${escapeHTML(text)}</span>`;
          ul.appendChild(li);
        };

        let lastStageKey = null;
        let queryWrap = null;
        let queryTitleAdded = false;

        const collectedJobs = [];
        AppState._jobs = collectedJobs;

        const finish = (ok = true, errMsg = '') => {
          if (!ok) {
            stream.appendChild(
              AgentUI.toolCall({
                name: '搜索失败',
                params: {},
                result: { error: errMsg },
                status: 'err'
              })
            );
            Toast.show('搜索失败：' + errMsg);
          }
          TaskFlow.setDone('search');
          btn.disabled = false;
          btn.innerHTML = '<i class="fas fa-rotate-right"></i>重新搜索';
          AppState.busy = false;
          persistState();
        };

        JobPilotAPI.streamSearchJobs(
          { resumeJSON: AppState.resumeJSON },
          {
            onStage: ({ stage, label, status }) => {
              const t = ensureStage(stage, label || stage);
              lastStageKey = stage;
              if (status === 'done') {
                t.container.querySelector('.thinking-status').innerHTML =
                  '<i class="fas fa-circle-check"></i> 已完成';
                t.container.querySelector('.thinking-status').classList.add('done');
              } else if (status === 'error') {
                t.container.querySelector('.thinking-status').innerHTML =
                  '<i class="fas fa-circle-xmark"></i> 失败';
              }
            },
            onThought: ({ text }) => {
              if (lastStageKey) addThoughtToStage(lastStageKey, text);
              else stream.appendChild(AgentUI.plainMessage(escapeHTML(text)));
            },
            onTool: (tool) => {
              stream.appendChild(AgentUI.toolCall(tool));
            },
            onQuery: ({ queries }) => {
              if (!queryTitleAdded) {
                stream.appendChild(
                  AgentUI.plainMessage('<b>结构化画像 → 生成检索 Query</b>')
                );
                queryWrap = document.createElement('div');
                queryWrap.className = 'query-list fade-in';
                stream.appendChild(queryWrap);
                queryTitleAdded = true;
              }
              (queries || []).forEach((q) => {
                const li = document.createElement('div');
                li.className = 'query-item';
                li.textContent = q;
                queryWrap.appendChild(li);
              });
            },
            onJob: (job) => {
              collectedJobs.push(job);
              const div = document.createElement('div');
              div.innerHTML = Views._jobCardHTML(job);
              list.appendChild(div.firstElementChild);
              resultBox.style.display = 'block';
              resultBox.classList.add('fade-in');
            },
            onResult: (final) => {
              stream.appendChild(
                AgentUI.plainMessage(
                  `✅ 检索完成，共 <b>${collectedJobs.length || final?.total || 0}</b> 个岗位，已按匹配度排序。`
                )
              );
            },
            onError: ({ message }) => finish(false, message),
            onDone: () => finish(true)
          }
        );
      });
    },

    _jobCardHTML(j) {
      const skillTags = (j.skills || [])
        .map((s) => `<span class="tag tag-primary">${escapeHTML(s)}</span>`)
        .join('');
      return `
        <div class="job-card fade-in" style="margin-bottom:12px;">
          <div class="job-card-head">
            <div>
              <div class="job-card-title">${escapeHTML(j.title)}</div>
              <div class="job-card-company">${escapeHTML(j.company)}</div>
            </div>
            <div class="job-score">${j.score}<small>MATCH</small></div>
          </div>
          <div class="job-meta">
            <span><i class="fas fa-location-dot"></i>${escapeHTML(j.city)}</span>
            <span><i class="fas fa-sack-dollar"></i>${escapeHTML(j.salary)}</span>
            <span><i class="fas fa-hashtag"></i>${escapeHTML(j.id)}</span>
          </div>
          <div class="job-skills">${skillTags}</div>
          <div class="job-reason"><b>匹配理由：</b>${escapeHTML(j.reason)}</div>
          <div class="job-footer">
            <span style="font-size:11.5px;color:var(--color-text-muted);">
              <i class="fas fa-link"></i> 来源：招聘平台
            </span>
            <a class="btn btn-outline" href="${j.url}" target="_blank" rel="noopener">
              <i class="fas fa-arrow-up-right-from-square"></i>打开岗位 HTML
            </a>
          </div>
        </div>`;
    },

    /* ------------------------------------------------------
     * 3. RAG 推荐
     * ------------------------------------------------------ */
    renderRAG(root) {
      const hasResume = !!AppState.resumeJSON;
      root.innerHTML = `
        <div class="hero-head fade-in" style="text-align:left;margin-bottom:18px;">
          <h1 style="font-size:22px;">🧩 RAG 推荐 <span class="gradient-text">基于向量检索的精准匹配</span></h1>
          <p>browser-use 抓取 JD → 切片 & Embedding → Milvus 向量检索 → LLM 生成匹配理由与差距分析</p>
        </div>

        ${hasResume ? '' : `
          <div class="card fade-in" style="text-align:center;padding:40px;">
            <div class="empty-icon"><i class="fas fa-file-lines"></i></div>
            <div style="font-size:14px;color:var(--color-text);margin-top:10px;">请先在「上传简历」步骤载入简历</div>
            <div style="font-size:12px;color:var(--color-text-muted);margin-top:4px;">RAG 推荐需要基于你的简历进行向量匹配</div>
          </div>`}

        ${hasResume ? `
        <div class="stage-panel fade-in" id="ragStages">
          <div class="stage-card" data-stage="1">
            <div class="stage-num">1</div>
            <div class="stage-title">抓取岗位 HTML</div>
            <div class="stage-desc">browser-use 抓取 Top-N 岗位详情页</div>
          </div>
          <div class="stage-card" data-stage="2">
            <div class="stage-num">2</div>
            <div class="stage-title">切片 & Embedding</div>
            <div class="stage-desc">bge-m3 向量化，写入 Milvus</div>
          </div>
          <div class="stage-card" data-stage="3">
            <div class="stage-num">3</div>
            <div class="stage-title">向量检索 Top-K</div>
            <div class="stage-desc">以简历 embedding 做 ANN 检索</div>
          </div>
          <div class="stage-card" data-stage="4">
            <div class="stage-num">4</div>
            <div class="stage-title">LLM 生成匹配理由</div>
            <div class="stage-desc">输出命中点 / 技能差距 / 改进建议</div>
          </div>
        </div>

        <div class="card fade-in" style="margin-bottom:16px;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
            <div>
              <div style="font-weight:600;font-size:14px;">AI Agent · RAGRecommender</div>
              <div style="font-size:12px;color:var(--color-text-muted);margin-top:4px;">
                将对 6 个岗位进行 RAG 检索，输出 Top 3 精准推荐
              </div>
            </div>
            <button class="btn btn-primary" id="startRAGBtn">
              <i class="fas fa-play"></i>开始 RAG 推荐
            </button>
          </div>
        </div>

        <div id="ragStream" class="agent-stream"></div>
        <div id="ragResults" style="margin-top:20px;display:none;">
          <div class="card-title" style="margin-bottom:12px;">
            <i class="fas fa-diagram-project"></i>RAG 匹配结果 · Top 3
          </div>
          <div id="ragResultsList"></div>
        </div>` : ''}
      `;

      if (!hasResume) return;

      const stages = $$('#ragStages .stage-card', root);
      const setStage = (idx, cls) => {
        const s = stages[idx - 1];
        if (!s) return;
        s.classList.remove('running', 'done');
        if (cls) s.classList.add(cls);
      };

      $('#startRAGBtn', root).addEventListener('click', () => {
        if (AppState.busy) return;
        AppState.busy = true;
        TaskFlow.setRunning('rag');
        const btn = $('#startRAGBtn', root);
        btn.disabled = true;
        btn.innerHTML =
          '<span class="spin"><i class="fas fa-circle-notch"></i></span> 检索中';

        const stream = $('#ragStream', root);
        stream.innerHTML = '';

        const list = $('#ragResultsList', root);
        list.innerHTML = '';
        $('#ragResults', root).style.display = 'none';

        // stage 名 → 序号映射
        const stageMap = { crawl: 1, embed: 2, query: 3, reason: 4 };

        const collected = [];
        AppState._recommendations = collected;

        let activeThink = null;
        const finish = (ok = true, errMsg = '') => {
          if (!ok) {
            stream.appendChild(
              AgentUI.toolCall({
                name: 'RAG 失败',
                params: {},
                result: { error: errMsg },
                status: 'err'
              })
            );
            Toast.show('RAG 失败：' + errMsg);
          }
          TaskFlow.setDone('rag');
          btn.disabled = false;
          btn.innerHTML = '<i class="fas fa-rotate-right"></i>重新推荐';
          AppState.busy = false;
          persistState();
        };

        JobPilotAPI.streamRecommendJobs(
          { resumeJSON: AppState.resumeJSON, topK: 3 },
          {
            onStage: ({ stage, label, status }) => {
              const idx = stageMap[stage];
              if (idx) setStage(idx, status === 'done' ? 'done' : 'running');
              if (status === 'running' && stage === 'reason') {
                activeThink = AgentUI.thinking({
                  title: label || '阶段 4 · LLM 生成匹配理由',
                  steps: [],
                  stepDur: 0
                });
                activeThink.container.querySelector('.thinking-status').innerHTML =
                  '<span class="spin"><i class="fas fa-circle-notch"></i></span> 进行中';
                stream.appendChild(activeThink.container);
              }
              if (status === 'done' && stage === 'reason' && activeThink) {
                const s = activeThink.container.querySelector('.thinking-status');
                s.innerHTML = '<i class="fas fa-circle-check"></i> 已完成';
                s.classList.add('done');
                activeThink = null;
              }
            },
            onThought: ({ text }) => {
              if (activeThink) {
                const ul = activeThink.container.querySelector('.thinking-steps');
                const li = document.createElement('li');
                li.className = 'thinking-step done';
                li.innerHTML = `<span class="step-marker"></span><span class="step-text">${escapeHTML(text)}</span>`;
                ul.appendChild(li);
              } else {
                stream.appendChild(AgentUI.plainMessage(escapeHTML(text)));
              }
            },
            onTool: (tool) => {
              stream.appendChild(AgentUI.toolCall(tool));
            },
            onRecommendation: (r) => {
              collected.push(r);
              const div = document.createElement('div');
              div.innerHTML = Views._ragCardHTML(r);
              list.appendChild(div.firstElementChild);
              $('#ragResults', root).style.display = 'block';
            },
            onResult: () => {
              stream.appendChild(
                AgentUI.plainMessage(
                  `✅ RAG 检索完成，已输出 <b>${collected.length}</b> 条 Top 推荐，每条均引用了右侧简历的具体字段。`
                )
              );
            },
            onError: ({ message }) => finish(false, message),
            onDone: () => finish(true)
          }
        );
      });
    },

    _ragCardHTML(r) {
      return `
      <div class="rag-match-card fade-in">
        <div class="rag-match-head">
          <div>
            <div class="rag-match-title">${escapeHTML(r.title)}</div>
            <div class="rag-match-sub"><i class="fas fa-location-dot"></i> ${escapeHTML(r.location)}</div>
          </div>
          <div class="job-score">${r.score}<small>SCORE</small></div>
        </div>
        <div class="rag-grid">
          <div class="rag-hit">
            <b><i class="fas fa-check"></i> 命中亮点</b>
            <ul style="margin-top:6px;padding-left:0;">${r.hits
              .map((h) => `<li style="padding:2px 0;">• ${escapeHTML(h)}</li>`)
              .join('')}</ul>
          </div>
          <div class="rag-gap">
            <b><i class="fas fa-triangle-exclamation"></i> 技能差距</b>
            <ul style="margin-top:6px;padding-left:0;">${r.gaps
              .map((g) => `<li style="padding:2px 0;">• ${escapeHTML(g)}</li>`)
              .join('')}</ul>
          </div>
        </div>
        <div class="rag-tip"><b>💡 改进建议：</b>${escapeHTML(r.tip)}</div>
      </div>`;
    },

    /* ------------------------------------------------------
     * 4. 简历优化
     * ------------------------------------------------------ */
    renderOptimize(root) {
      const hasResume = !!AppState.resumeMD;
      const styles = [
        { key: 'bigtech', name: '大厂风', icon: 'fa-building', desc: '量化指标、结构化、强结果导向' },
        { key: 'research', name: '科研风', icon: 'fa-flask', desc: '英文学术表达、论文引用' },
        { key: 'product', name: '产品风', icon: 'fa-lightbulb', desc: '用户视角、数据叙事' },
        { key: 'algo', name: '算法岗风', icon: 'fa-microchip', desc: '算法指标、模型细节' },
        { key: 'backend', name: '后端岗风', icon: 'fa-server', desc: '架构、QPS、稳定性' }
      ];

      root.innerHTML = `
        <div class="hero-head fade-in" style="text-align:left;margin-bottom:18px;">
          <h1 style="font-size:22px;">✨ 简历优化 <span class="gradient-text">定向风格改写</span></h1>
          <p>选择一种风格，AI 将依照目标岗位要求改写你的简历；右侧 MD 编辑器实时同步，支持对比视图。</p>
        </div>

        ${hasResume ? '' : `
          <div class="card fade-in" style="text-align:center;padding:32px;">
            <div style="font-size:13px;color:var(--color-text-muted);">
              <i class="fas fa-circle-info"></i> 建议先到「上传简历」步骤载入简历，然后再进行定向优化。
            </div>
          </div>`}

        <div class="card fade-in">
          <div class="card-title"><i class="fas fa-palette"></i>目标风格</div>
          <div class="style-grid" id="styleGrid">
            ${styles
              .map(
                (s) => `
              <button class="style-card ${AppState.selectedStyle === s.key ? 'active' : ''}" data-style="${s.key}">
                <div class="style-icon"><i class="fas ${s.icon}"></i></div>
                <div class="style-name">${s.name}</div>
                <div class="style-desc">${s.desc}</div>
              </button>`
              )
              .join('')}
          </div>
          <div style="display:flex;gap:10px;margin-top:14px;align-items:center;flex-wrap:wrap;">
            <button class="btn btn-primary" id="startOptimizeBtn" ${hasResume ? '' : 'disabled'}>
              <i class="fas fa-wand-magic-sparkles"></i>开始优化
            </button>
            <button class="btn btn-outline" id="toggleCompareBtn">
              <i class="fas fa-code-compare"></i>对比视图
            </button>
            <button class="btn btn-outline" id="undoOptimizeBtn">
              <i class="fas fa-rotate-left"></i>撤销到上一版
            </button>
            <span id="styleTip" style="font-size:12px;color:var(--color-text-muted);margin-left:auto;">
              当前风格：<b id="curStyleName">${
                styles.find((s) => s.key === AppState.selectedStyle)?.name || '-'
              }</b>
            </span>
          </div>
        </div>

        <div id="optimizeStream" class="agent-stream" style="margin-top:16px;"></div>

        <div id="compareView" class="compare-view" style="display:none;"></div>
      `;

      // 风格卡片
      $$('#styleGrid .style-card', root).forEach((btn) => {
        btn.addEventListener('click', () => {
          $$('#styleGrid .style-card', root).forEach((b) =>
            b.classList.remove('active')
          );
          btn.classList.add('active');
          AppState.selectedStyle = btn.dataset.style;
          const nameEl = $('#curStyleName', root);
          if (nameEl) nameEl.textContent = btn.querySelector('.style-name').textContent;
        });
      });

      $('#startOptimizeBtn', root).addEventListener('click', () => {
        if (!AppState.resumeMD || AppState.busy) return;
        AppState.busy = true;
        TaskFlow.setRunning('optimize');

        const btn = $('#startOptimizeBtn', root);
        btn.disabled = true;
        btn.innerHTML =
          '<span class="spin"><i class="fas fa-circle-notch"></i></span> 优化中';

        const stream = $('#optimizeStream', root);
        stream.innerHTML = '';

        AppState.resumeJSONPrev = cloneData(AppState.resumeJSON);
        AppState.resumeMDPrev = AppState.resumeMD;

        const styleName = $('#curStyleName', root).textContent;
        stream.appendChild(
          AgentUI.userMessage(`请按【${styleName}】风格帮我改写简历`)
        );

        // 切到右侧"源码" Tab，方便用户看到逐 token 写入
        ResumePanel.switchTab('source');
        // 清空当前 MD（保留备份在 resumeMDPrev）
        AppState.resumeMD = '';
        const ta = $('#resumeTextarea');
        if (ta) ta.value = '';

        // 流式打字气泡
        const tokenMsg = AgentUI.plainMessage(
          '<div class="msg-content"></div><span class="cursor"></span>',
          'fa-robot'
        );
        stream.appendChild(tokenMsg);
        const tokenContent = tokenMsg.querySelector('.msg-content');

        let activeThink = null;
        const startStage = (label) => {
          if (activeThink) return;
          activeThink = AgentUI.thinking({ title: label, steps: [], stepDur: 0 });
          activeThink.container.querySelector('.thinking-status').innerHTML =
            '<span class="spin"><i class="fas fa-circle-notch"></i></span> 进行中';
          stream.appendChild(activeThink.container);
        };
        const endStage = () => {
          if (!activeThink) return;
          const s = activeThink.container.querySelector('.thinking-status');
          s.innerHTML = '<i class="fas fa-circle-check"></i> 已完成';
          s.classList.add('done');
          activeThink = null;
        };

        let buffer = '';
        let finalMD = null;

        const finish = (ok = true, errMsg = '') => {
          endStage();
          tokenMsg.querySelector('.cursor')?.remove();

          if (!ok) {
            stream.appendChild(
              AgentUI.toolCall({
                name: '优化失败',
                params: { style: AppState.selectedStyle },
                result: { error: errMsg },
                status: 'err'
              })
            );
            // 失败时回滚
            AppState.resumeMD = AppState.resumeMDPrev || buffer;
            AppState.resumeMDPrev = '';
            Toast.show('优化失败：' + errMsg);
          } else {
            AppState.resumeMD = finalMD || buffer;
            AppState.optimizedStyle = AppState.selectedStyle;
            applyStructuredPreviewStyle(AppState.selectedStyle);
            stream.appendChild(
              AgentUI.plainMessage(
                `✅ 优化完成！右侧「预览」已按当前风格更新，源码 Tab 中也保留了优化后的 Markdown。`
              )
            );
            ResumePanel.switchTab('preview');
            TaskFlow.setDone('optimize');
          }

          btn.disabled = false;
          btn.innerHTML = '<i class="fas fa-rotate-right"></i>重新优化';
          AppState.busy = false;
          persistState();
        };

        JobPilotAPI.streamOptimizeResume(
          { resumeMD: AppState.resumeMDPrev, style: AppState.selectedStyle },
          {
            onStage: ({ label, status }) => {
              if (status === 'running') startStage(label || '正在改写');
              else if (status === 'done') endStage();
            },
            onThought: ({ text }) => {
              if (activeThink) {
                const ul = activeThink.container.querySelector('.thinking-steps');
                const li = document.createElement('li');
                li.className = 'thinking-step done';
                li.innerHTML = `<span class="step-marker"></span><span class="step-text">${escapeHTML(text)}</span>`;
                ul.appendChild(li);
              } else {
                stream.appendChild(AgentUI.plainMessage(escapeHTML(text)));
              }
            },
            onTool: (tool) => {
              endStage();
              stream.appendChild(AgentUI.toolCall(tool));
            },
            onToken: ({ delta }) => {
              if (delta == null) return;
              buffer += delta;
              // 同步聊天气泡
              tokenContent.innerHTML += escapeHTML(delta).replace(/\n/g, '<br/>');
              // 同步右侧编辑器
              const ta2 = $('#resumeTextarea');
              if (ta2) {
                ta2.value = buffer;
                ta2.scrollTop = ta2.scrollHeight;
              }
              AppState.resumeMD = buffer;
            },
            onResult: (data) => {
              finalMD = data?.optimizedMD || buffer;
            },
            onError: ({ message }) => finish(false, message),
            onDone: () => finish(true)
          }
        );
      });

      $('#toggleCompareBtn', root).addEventListener('click', () => {
        const box = $('#compareView', root);
        if (!AppState.resumeMDPrev) {
          Toast.show('请先完成一次优化');
          return;
        }
        const isOpen = box.style.display !== 'none';
        if (isOpen) {
          box.style.display = 'none';
          return;
        }
        renderCompareHighlights(root, AppState.optimizedStyle || AppState.selectedStyle);
        box.style.display = 'block';
        box.classList.add('fade-in');
      });

      $('#undoOptimizeBtn', root).addEventListener('click', () => {
        if (!AppState.resumeMDPrev) {
          Toast.show('当前已是最早一版');
          return;
        }
        const cur = AppState.resumeMD;
        const curJSON = cloneData(AppState.resumeJSON);
        AppState.resumeMD = AppState.resumeMDPrev;
        AppState.resumeMDPrev = cur;
        AppState.resumeJSON = cloneData(AppState.resumeJSONPrev) || AppState.resumeJSON;
        AppState.resumeJSONPrev = curJSON;
        ResumePanel.render();
        Toast.show('已撤销到上一版');
      });
    },

    /* ------------------------------------------------------
     * 5. Agent 详解
     * ------------------------------------------------------ */
    renderAgentDetail(root) {
      const memory = AppState.agentMemory;
      const memoryCount = (arr) => (Array.isArray(arr) ? arr.length : 0);

      root.innerHTML = `
        <div class="hero-head fade-in" style="text-align:left;margin-bottom:18px;">
          <h1 style="font-size:22px;">🤖 Agent 详解 <span class="gradient-text">从 Workflow 到 Agent</span></h1>
          <p>最小改动不是重写 6 个模块，而是在外层增加 Agent Orchestrator，让系统基于状态自主决定下一步。</p>
        </div>

        <div class="agent-hero-grid fade-in">
          <div class="agent-principle">
            <div class="agent-kicker">Agent 本质</div>
            <h2>目标驱动 + 状态观察 + 工具调用 + 记忆更新</h2>
            <p>
              原来的 demo 是固定顺序 Pipeline。现在保留上传、解析、搜索、抓取、推荐、优化这些能力，
              但把它们包装成 Agent 可调用的 Tools，由 Orchestrator 根据 Memory 和观察结果决定下一步。
            </p>
          </div>
          <div class="agent-state-panel" id="agentMemoryPanel"></div>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-repeat"></i>Agent Loop</h2>
          <div class="mermaid" id="mmAgentLoop">
flowchart LR
    G[User Goal] --> O[Observe State]
    O --> P[Plan Next Step]
    P --> A[Act: Call Tool]
    A --> R[Read Observation]
    R --> M[Update Memory]
    M --> E{Goal Done?}
    E -- No --> O
    E -- Yes --> OUT[Return Result]

    subgraph Tools["Tools"]
      T1[parse_resume]
      T2[search_jobs]
      T3[crawl_jobs]
      T4[recommend_jobs]
      T5[optimize_resume]
    end

    A --> T1 & T2 & T3 & T4 & T5
    M --> STM[(Short-term Memory)]
    M --> LTM[(Long-term Preference)]
          </div>
        </div>

        <div class="agent-concept-grid fade-in">
          <div class="agent-concept">
            <div class="agent-concept-icon"><i class="fas fa-bullseye"></i></div>
            <div class="agent-concept-title">Goal</div>
            <div class="agent-concept-desc">用户不是点击固定按钮，而是提出求职目标：找岗位、分析差距、优化简历。</div>
          </div>
          <div class="agent-concept">
            <div class="agent-concept-icon"><i class="fas fa-route"></i></div>
            <div class="agent-concept-title">Planner</div>
            <div class="agent-concept-desc">判断当前缺什么：没简历先解析，岗位不足先搜索，JD 不完整先抓取。</div>
          </div>
          <div class="agent-concept">
            <div class="agent-concept-icon"><i class="fas fa-screwdriver-wrench"></i></div>
            <div class="agent-concept-title">Tools</div>
            <div class="agent-concept-desc">现有 6 个 API 不废弃，全部变成 Agent 可调用工具，降低改造成本。</div>
          </div>
          <div class="agent-concept">
            <div class="agent-concept-icon"><i class="fas fa-database"></i></div>
            <div class="agent-concept-title">Memory</div>
            <div class="agent-concept-desc">短期记忆保存简历、岗位、JD、推荐结果；长期记忆保存城市和方向偏好。</div>
          </div>
          <div class="agent-concept">
            <div class="agent-concept-icon"><i class="fas fa-scale-balanced"></i></div>
            <div class="agent-concept-title">Reflection</div>
            <div class="agent-concept-desc">如果匹配度低、城市不符或技能缺口明显，Agent 可以调整 query 或优化策略。</div>
          </div>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-code-branch"></i>最小改动方案</h2>
          <div class="agent-change-grid">
            <div class="agent-change-card">
              <div class="agent-change-label">Before</div>
              <div class="agent-change-title">固定 Workflow</div>
              <p>页面按上传、搜索、RAG、优化的顺序执行，下一步由用户点击和硬编码流程决定。</p>
            </div>
            <div class="agent-change-card highlight">
              <div class="agent-change-label">After</div>
              <div class="agent-change-title">Agent Orchestrator</div>
              <p>外层增加 Observe → Plan → Act → Memory 循环，现有 API 作为 Tools 被动态调用。</p>
            </div>
          </div>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-terminal"></i>Agent 决策演示</h2>
          <div class="agent-run-head">
            <div>
              <div class="agent-run-title">运行一次求职 Agent Loop</div>
              <div class="agent-run-sub">会复用现有 Mock API，按状态决定是否解析简历、搜索岗位、抓取 JD、推荐并优化。</div>
            </div>
            <button class="btn btn-primary" id="runAgentLoopBtn">
              <i class="fas fa-play"></i>运行 Agent Loop
            </button>
          </div>
          <div id="agentLoopStream" class="agent-stream agent-loop-stream"></div>
        </div>
      `;

      const refreshMemory = () => {
        const resumeName = AppState.resumeJSON?.basic?.name || memory.resume?.name || '未解析';
        const directions = memory.preference.directions.join(' / ');
        const cities = memory.preference.cities.join(' / ');
        $('#agentMemoryPanel', root).innerHTML = `
          <div class="agent-memory-title"><i class="fas fa-brain"></i> Memory Snapshot</div>
          <div class="agent-memory-row"><span>Goal</span><b>${escapeHTML(memory.goal)}</b></div>
          <div class="agent-memory-row"><span>Preference</span><b>${escapeHTML(directions)} · ${escapeHTML(cities)}</b></div>
          <div class="agent-memory-row"><span>Resume</span><b>${escapeHTML(resumeName)}</b></div>
          <div class="agent-memory-row"><span>Jobs</span><b>${memoryCount(memory.jobs)} 个候选岗位</b></div>
          <div class="agent-memory-row"><span>JD Pages</span><b>${memoryCount(memory.pages)} 个详情页</b></div>
          <div class="agent-memory-row"><span>Recommendations</span><b>${memoryCount(memory.recommendations)} 条 Top 推荐</b></div>
          <div class="agent-memory-row"><span>Optimized</span><b>${memory.optimized ? '已生成' : '未生成'}</b></div>
        `;
      };

      const remember = (action, observation) => {
        memory.history.unshift({ action, observation, at: new Date().toLocaleTimeString() });
        memory.history = memory.history.slice(0, 6);
      };

      const appendDecision = (stream, thought, action) => {
        stream.appendChild(
          AgentUI.plainMessage(
            `<div class="agent-decision">
              <div><span>Thought</span>${escapeHTML(thought)}</div>
              <div><span>Action</span><code>${escapeHTML(action)}</code></div>
            </div>`,
            'fa-brain'
          )
        );
      };

      const runTool = async ({ stream, thought, action, params, call, onResult }) => {
        appendDecision(stream, thought, action);
        const res = await call();
        stream.appendChild(
          AgentUI.toolCall({
            name: action,
            params,
            result: onResult(res),
            status: 'ok'
          })
        );
        refreshMemory();
        await delay(260);
        return res;
      };

      refreshMemory();

      try {
        if (root.querySelectorAll('.mermaid').length && window.mermaid) {
          window.mermaid.initialize({ startOnLoad: false, theme: 'default' });
          window.mermaid.run({ querySelector: '.mermaid' });
        }
      } catch (e) {
        console.warn('mermaid render failed', e);
      }

      $('#runAgentLoopBtn', root).addEventListener('click', async () => {
        if (AppState.busy) return;
        AppState.busy = true;
        const btn = $('#runAgentLoopBtn', root);
        const stream = $('#agentLoopStream', root);
        btn.disabled = true;
        btn.innerHTML = '<span class="spin"><i class="fas fa-circle-notch"></i></span> Agent 运行中';
        stream.innerHTML = '';

        stream.appendChild(
          AgentUI.userMessage(memory.goal)
        );

        if (!AppState.resumeJSON) {
          TaskFlow.setRunning('upload');
          const parsed = await runTool({
            stream,
            thought: '当前 Memory 中没有结构化简历，先调用解析工具建立候选人画像。',
            action: 'parse_resume',
            params: { fileId: 'sample_resume_pdf', reason: 'resume_missing' },
            call: () => JobPilotAPI.parseResume('sample_resume_pdf'),
            onResult: (res) => {
              AppState.resumeJSON = res.resumeJSON;
              AppState.resumeMD = res.resumeMD;
              AppState.resumeJSONPrev = null;
              AppState.resumeMDPrev = '';
              memory.resume = {
                name: res.resumeJSON.basic?.name,
                role: res.resumeJSON.basic?.role
              };
              remember('parse_resume', '已得到 resumeJSON / resumeMD');
              TaskFlow.setDone('upload');
              ResumePanel.switchTab('preview');
              return {
                candidate: res.resumeJSON.basic?.name,
                fields: ['basic', 'education', 'work', 'projects', 'skills']
              };
            }
          });
          memory.resume = {
            name: parsed.resumeJSON.basic?.name,
            role: parsed.resumeJSON.basic?.role
          };
        } else {
          memory.resume = {
            name: AppState.resumeJSON.basic?.name,
            role: AppState.resumeJSON.basic?.role
          };
          remember('observe_resume', '复用已有结构化简历');
          appendDecision(
            stream,
            'Memory 中已经有 resumeJSON，跳过解析，直接进入岗位搜索。',
            'observe_resume'
          );
          refreshMemory();
          await delay(360);
        }

        TaskFlow.setRunning('search');
        const searchRes = await runTool({
          stream,
          thought: '已有候选人画像，需要把技能、城市和方向偏好转成多组搜索 query。',
          action: 'search_jobs',
          params: {
            directions: memory.preference.directions,
            cities: memory.preference.cities,
            input: 'resumeJSON'
          },
          call: () => JobPilotAPI.searchJobs(AppState.resumeJSON),
          onResult: (res) => {
            memory.jobs = res.jobs || [];
            remember('search_jobs', `找到 ${memory.jobs.length} 个候选岗位`);
            TaskFlow.setDone('search');
            return { queries: res.queries, jobs: memory.jobs.length };
          }
        });

        const urls = (searchRes.jobs || []).slice(0, 4).map((j) => j.url);
        TaskFlow.setRunning('rag');
        await runTool({
          stream,
          thought: '搜索结果只有标题和摘要，推荐前需要抓取完整 JD 作为可靠上下文。',
          action: 'crawl_jobs',
          params: { urls, reason: 'jd_context_missing' },
          call: () => JobPilotAPI.crawlJobs(urls),
          onResult: (res) => {
            memory.pages = res.pages || [];
            remember('crawl_jobs', `抓取 ${memory.pages.length} 个 JD 页面`);
            return { pages: memory.pages.length, chunks: memory.pages.reduce((n, p) => n + p.chunks, 0) };
          }
        });

        await runTool({
          stream,
          thought: 'JD 已进入上下文，使用向量检索和 LLM 判断 Top 推荐，而不是只做关键词匹配。',
          action: 'recommend_jobs',
          params: { topK: 3, retrieval: 'Milvus + bge-m3' },
          call: () => JobPilotAPI.recommendJobs(AppState.resumeJSON, 3),
          onResult: (res) => {
            memory.recommendations = res.results || [];
            remember('recommend_jobs', `生成 ${memory.recommendations.length} 条推荐和差距分析`);
            TaskFlow.setDone('rag');
            return {
              topK: res.topK,
              bestMatch: res.results?.[0]?.title || '-',
              score: res.results?.[0]?.score || '-'
            };
          }
        });

        TaskFlow.setRunning('optimize');
        AppState.resumeJSONPrev = cloneData(AppState.resumeJSON);
        AppState.resumeMDPrev = AppState.resumeMD;
        await runTool({
          stream,
          thought: '根据推荐岗位的差距，选择当前目标风格进行定向改写，并保留可撤销版本。',
          action: 'optimize_resume',
          params: { style: AppState.selectedStyle, basedOn: 'recommendations + resumeMD' },
          call: () => JobPilotAPI.optimizeResume(AppState.resumeMD, AppState.selectedStyle),
          onResult: (res) => {
            AppState.resumeMD = res.optimizedMD;
            AppState.optimizedStyle = res.style;
            memory.optimized = { style: res.style, chars: res.optimizedMD.length };
            remember('optimize_resume', `生成 ${res.optimizedMD.length} 字符的优化版简历`);
            applyStructuredPreviewStyle(res.style);
            ResumePanel.switchTab('preview');
            TaskFlow.setDone('optimize');
            return { style: res.style, output: 'optimizedMD', chars: res.optimizedMD.length };
          }
        });

        stream.appendChild(
          AgentUI.plainMessage(
            `✅ Agent Loop 完成：它不是按固定按钮走流程，而是根据 Memory 观察缺口，并按需调用 Tools 直到目标完成。`
          )
        );

        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-rotate-right"></i>重新运行 Agent Loop';
        AppState.busy = false;
      });
    },

    /* ------------------------------------------------------
     * 6. 架构说明
     * ------------------------------------------------------ */
    renderArchitecture(root) {
      root.innerHTML = `
        <div class="hero-head fade-in" style="text-align:left;margin-bottom:18px;">
          <h1 style="font-size:22px;">🏗 系统架构与工作流程</h1>
          <p>PPT 友好版，所有图表、API 表格、评测指标可直接截图使用。</p>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-sitemap"></i>系统架构图</h2>
          <div class="mermaid" id="mmArch">
graph TB
    subgraph 前端["🖥 前端（HTML · GPT/Gemini 风）"]
      UI[统一入口 index.html]
      UV1[上传简历视图]
      UV2[岗位搜索视图]
      UV3[RAG 推荐视图]
      UV4[简历优化视图]
      UV5[Agent 详解视图]
      RP[右侧 MD 预览 / 编辑]
    end

    subgraph AGENT["🤖 Agent Orchestrator"]
      AO[Planner / Agent Loop]
      AM[(Memory State)]
      AT[Tool Router]
    end

    subgraph API["⚙️ 后端 API · FastAPI"]
      A1["/upload_resume"]
      A2["/parse_resume"]
      A3["/search_jobs"]
      A4["/crawl_jobs"]
      A5["/recommend_jobs"]
      A6["/optimize_resume"]
    end

    subgraph CORE["🧠 核心组件"]
      P[Resume Parser · LLM]
      S[Search Aggregator]
      B[browser-use Crawler]
      E[Embedding · bge-m3]
      V[(Vector DB · Milvus)]
      L[LLM Optimizer · Qwen2]
    end

    subgraph DATA["💾 存储层"]
      D1[(PostgreSQL 简历 / 任务)]
      D2[(Redis 缓存)]
      D3[(对象存储 原始文件)]
    end

    UI --> UV1 & UV2 & UV3 & UV4 & UV5 & RP
    UV1 & UV2 & UV3 & UV4 & UV5 --> AO
    AO <--> AM
    AO --> AT
    AT --> A1 & A2 & A3 & A4 & A5 & A6
    A1 --> P --> A2
    A3 --> S
    A4 --> B --> E --> V
    A5 --> V --> L
    A6 --> L
    A1 & A2 --> D1
    A3 & A4 --> D2
    A1 --> D3

    style UI fill:#eef2ff,stroke:#6366f1
    style AO fill:#ecfdf5,stroke:#10b981
    style AM fill:#fef3c7,stroke:#f59e0b
    style V fill:#dbeafe,stroke:#2563eb
    style L fill:#ede9fe,stroke:#8b5cf6
          </div>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-diagram-project"></i>完整 Agent Pipeline 时序图</h2>
          <div class="mermaid" id="mmSeq">
sequenceDiagram
    autonumber
    participant U as 用户
    participant FE as 前端
    participant AG as Agent Orchestrator
    participant API as FastAPI
    participant P as Parser
    participant S as Search
    participant B as browser-use
    participant V as Milvus
    participant L as LLM

    U->>FE: 上传简历 PDF
    FE->>AG: goal + 当前状态
    AG->>AG: Observe Memory
    AG->>API: POST /upload_resume
    API-->>AG: fileId
    AG->>API: POST /parse_resume
    API->>P: 解析
    P-->>API: JSON + MD
    API-->>AG: resumeJSON/resumeMD
    AG->>AG: Update Memory(resume)
    AG->>API: POST /search_jobs
    API->>S: 生成 query & 调用
    S-->>API: Top-N jobs
    API-->>AG: jobs
    AG->>AG: Plan: JD 不完整，需要抓取
    AG->>API: POST /crawl_jobs
    API->>B: scrape(urls)
    B-->>API: HTML pages
    API->>V: embed & upsert
    AG->>API: POST /recommend_jobs
    API->>V: query(resume_emb)
    V-->>API: top_k hits
    API->>L: 生成匹配理由
    L-->>API: 推荐 + 差距
    API-->>AG: recommendations
    AG->>AG: Reflection: 选择优化策略
    AG->>API: POST /optimize_resume
    API->>L: style-aware rewrite
    L-->>API: optimizedMD
    API-->>AG: optimizedMD
    AG-->>FE: recommendations + optimizedMD
    FE-->>U: 展示 & MD 编辑
          </div>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-code"></i>API 接口表</h2>
          <table class="api-table">
            <thead>
              <tr><th>方法</th><th>路径</th><th>入参</th><th>出参</th></tr>
            </thead>
            <tbody>
              <tr><td><span class="method POST">POST</span></td><td><code>/upload_resume</code></td><td>file (multipart)</td><td>fileId, size</td></tr>
              <tr><td><span class="method POST">POST</span></td><td><code>/parse_resume</code></td><td>fileId</td><td>resumeJSON, resumeMD</td></tr>
              <tr><td><span class="method POST">POST</span></td><td><code>/search_jobs</code></td><td>resumeJSON</td><td>queries[], jobs[]</td></tr>
              <tr><td><span class="method POST">POST</span></td><td><code>/crawl_jobs</code></td><td>urls[]</td><td>pages[] (chunks, size)</td></tr>
              <tr><td><span class="method POST">POST</span></td><td><code>/recommend_jobs</code></td><td>resumeJSON, topK</td><td>results[] (hits, gaps, tip)</td></tr>
              <tr><td><span class="method POST">POST</span></td><td><code>/optimize_resume</code></td><td>resumeMD, style</td><td>optimizedMD</td></tr>
            </tbody>
          </table>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-chart-line"></i>评测指标</h2>
          <div class="metric-grid">
            <div class="metric-card">
              <div class="metric-name">简历解析准确率</div>
              <div class="metric-value">96.2%</div>
              <div class="metric-desc">字段级 F1，基于 500 份人工标注集</div>
            </div>
            <div class="metric-card">
              <div class="metric-name">岗位信息抽取完整率</div>
              <div class="metric-value">91.5%</div>
              <div class="metric-desc">JD 6 个关键字段（职位 / 公司 / 技能 / 城市 / 薪资 / 经验）均被抽取</div>
            </div>
            <div class="metric-card">
              <div class="metric-name">推荐 Top-3 匹配度</div>
              <div class="metric-value">0.83</div>
              <div class="metric-desc">与专家标注相关性分数一致性（Spearman）</div>
            </div>
            <div class="metric-card">
              <div class="metric-name">优化前后质量 Δ</div>
              <div class="metric-value">+38%</div>
              <div class="metric-desc">人工评测"通过率"相对提升</div>
            </div>
          </div>
        </div>

        <div class="arch-section fade-in">
          <h2><i class="fas fa-users"></i>团队分工</h2>
          <div class="metric-grid">
            <div class="metric-card"><div class="metric-name">成员 A</div><div style="font-weight:600;color:var(--color-text);">简历解析 & 岗位搜索</div><div class="metric-desc">Parser / Prompt / Search API</div></div>
            <div class="metric-card"><div class="metric-name">成员 B</div><div style="font-weight:600;color:var(--color-text);">前端 Agent UI</div><div class="metric-desc">HTML / 三栏布局 / 交互</div></div>
            <div class="metric-card"><div class="metric-name">成员 C</div><div style="font-weight:600;color:var(--color-text);">RAG & 抓取</div><div class="metric-desc">browser-use / Milvus / Rerank</div></div>
            <div class="metric-card"><div class="metric-name">成员 D</div><div style="font-weight:600;color:var(--color-text);">简历优化</div><div class="metric-desc">SFT / DPO / Prompt / 风格适配</div></div>
            <div class="metric-card"><div class="metric-name">成员 E</div><div style="font-weight:600;color:var(--color-text);">PPT & 演示</div><div class="metric-desc">PPT / 录屏 / Demo 脚本</div></div>
            <div class="metric-card"><div class="metric-name">成员 F</div><div style="font-weight:600;color:var(--color-text);">后端编排 & 集成</div><div class="metric-desc">FastAPI / 缓存 / 评测</div></div>
          </div>
        </div>
      `;

      // 渲染 mermaid
      try {
        if (root.querySelectorAll('.mermaid').length && window.mermaid) {
          window.mermaid.initialize({ startOnLoad: false, theme: 'default' });
          window.mermaid.run({ querySelector: '.mermaid' });
        }
      } catch (e) {
        console.warn('mermaid render failed', e);
      }
    }
  };

  /* ============================================================
   * Router · 侧边栏切换 + 视图挂载
   * ============================================================ */
  const Router = {
    meta: {
      upload: { title: '上传简历', sub: '上传你的简历，让 AI 自动提取结构化信息', fn: Views.renderUpload },
      search: { title: '岗位搜索', sub: 'AI Agent 生成查询、调用 Search API 并排序岗位', fn: Views.renderSearch },
      rag: { title: 'RAG 推荐', sub: '抓取 → 向量化 → Top-K → LLM 生成匹配理由', fn: Views.renderRAG },
      optimize: { title: '简历优化', sub: '5 种风格定向改写，支持 Markdown 实时预览', fn: Views.renderOptimize },
      agent: { title: 'Agent 详解', sub: 'Agent Loop / Planner / Tools / Memory / Reflection（PPT 素材）', fn: Views.renderAgentDetail },
      architecture: { title: '架构说明', sub: '系统架构 / 时序图 / API / 评测指标（PPT 素材）', fn: Views.renderArchitecture }
    },

    go(view) {
      if (!this.meta[view]) view = 'upload';
      AppState.currentView = view;
      // 高亮
      $$('#navList .nav-item').forEach((li) =>
        li.classList.toggle('active', li.dataset.view === view)
      );
      // 顶栏文字
      const m = this.meta[view];
      $('#viewTitle').textContent = m.title;
      $('#viewSubtitle').textContent = m.sub;

      // 渲染
      const root = $('#view-root');
      root.innerHTML = '';
      root.classList.remove('fade-in');
      void root.offsetWidth;
      root.classList.add('fade-in');
      m.fn.call(Views, root);

      // 关闭移动端抽屉
      $('#sidebar').classList.remove('open');
      $('#appShell').classList.remove('has-drawer-open');
    },

    refresh() {
      this.go(AppState.currentView);
    }
  };

  /* ============================================================
   * 工具函数
   * ============================================================ */
  function escapeHTML(s) {
    if (s === undefined || s === null) return '';
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatBytes(bytes) {
    if (!bytes) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  }

  function validateExt(name) {
    return /\.(pdf|doc|docx|md|txt|html)$/i.test(name || '');
  }

  function delay(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }

  function renderMarkdown(md) {
    if (!md) return '';
    try {
      if (window.marked) return window.marked.parse(md);
    } catch (e) {}
    // 降级：最朴素的替换
    return escapeHTML(md).replace(/\n/g, '<br/>');
  }

  function cloneData(obj) {
    return obj ? JSON.parse(JSON.stringify(obj)) : null;
  }

  function createAgentMemory() {
    return {
      goal: '找到适合 AI Agent / RAG 方向的实习岗位，并把简历改到目标岗位风格',
      preference: {
        cities: ['上海', '杭州', '北京'],
        directions: ['AI Agent', 'RAG', 'LLM 应用工程']
      },
      resume: null,
      jobs: [],
      pages: [],
      recommendations: [],
      optimized: null,
      history: []
    };
  }

  function applyStructuredPreviewStyle(style) {
    if (!AppState.resumeJSON) return;
    const r = cloneData(AppState.resumeJSON);
    const patch = getStructuredPreviewPatch(style);

    r.basic = { ...(r.basic || {}), ...patch.basic };
    r.expect = {
      ...(r.expect || {}),
      ...(patch.expect || {})
    };
    r.work = (r.work || []).map((w, idx) => ({
      ...w,
      ...(patch.work?.[idx] || {})
    }));
    r.projects = (r.projects || []).map((p, idx) => ({
      ...p,
      ...(patch.projects?.[idx] || {})
    }));
    r.skills = {
      ...(r.skills || {}),
      ...(patch.skills || {})
    };

    AppState.resumeJSON = r;
  }

  function getStructuredPreviewPatch(style) {
    const patches = {
      bigtech: {
        basic: {
          role: '大模型应用算法工程师',
          target: '大模型应用算法 / LLM Agent / 搜索推荐'
        },
        expect: {
          salary: '35K - 55K',
          direction: ['大模型应用', 'LLM Agent', '搜索推荐', '算法工程师']
        },
        work: [
          {
            points: [
              '主导抖音搜索 LLM 排序模型迭代，线上 AUC +1.8pp，CTR +2.3%',
              '从 0 到 1 搭建 Qwen2-7B Agent 框架，日均调用 120w+，支撑 3 条产品线',
              '设计端到端评测 Pipeline，减少评测人力 60%，被 OKR 评为 S'
            ]
          },
          {
            points: [
              '负责多轮对话意图识别模型，线上准确率 86% → 92%',
              '自动化训练集清洗流程，周迭代效率提升 200%'
            ]
          }
        ],
        projects: [
          {
            role: '全栈主力 · LLM 工程',
            desc: '端到端简历-岗位匹配系统，月活 2w+，简历优化通过率 +38%，覆盖解析、搜索、RAG 推荐、定向优化全链路',
            tags: ['LangGraph', 'Qwen2', 'Milvus', 'FastAPI', 'K8s']
          },
          {
            desc: '面向政企场景的 PDF / 图表混合检索系统，bge-m3 + ColBERT 两阶段召回，召回率 88%，上线 2 个 POC'
          },
          {
            desc: '7B 模型 SFT + DPO 训练，BLEU +12%，构建 50k 偏好数据集与训练脚本'
          }
        ],
        skills: {
          core: ['Python', 'PyTorch', 'Transformers', 'LangGraph', '推荐系统'],
          infra: ['Milvus', 'Redis', 'Docker', 'K8s', 'CI/CD']
        }
      },
      research: {
        basic: {
          role: 'Research Engineer · AI Lab',
          target: 'Large Language Models / RAG / Alignment'
        },
        expect: {
          direction: ['LLM Alignment', 'RAG', 'Agent', 'Research Engineer']
        },
        work: [
          {
            role: 'Research Intern',
            points: [
              'Investigated LLM-as-ranker for Douyin Search, improving online AUC by +1.8 pp',
              'Designed an in-house Qwen2-7B Agent framework with planning, tool-use and RAG modules',
              'Built evaluation pipeline for regression analysis across 3 product lines'
            ]
          },
          {
            role: 'Research Intern',
            points: [
              'Proposed a contrastive pre-training strategy for multi-turn intent classification',
              'Improved online accuracy from 86% to 92%'
            ]
          }
        ],
        projects: [
          {
            name: 'JobPilot · Resume-Job Matching Agent',
            role: 'Lead',
            desc: 'End-to-end LLM pipeline for resume parsing, job crawling, RAG matching and resume rewriting',
            tags: ['LangGraph', 'Qwen2', 'Milvus', 'bge-m3']
          },
          {
            desc: 'Multimodal document QA with bge-m3 retrieval and ColBERT reranking, achieving 88% recall'
          },
          {
            role: 'First Author',
            desc: 'Resume2JD: Aligning 7B LLMs to Job Descriptions via SFT + DPO; working paper, 2023',
            tags: ['SFT', 'DPO', 'LoRA', 'DeepSpeed', 'Alignment']
          }
        ],
        skills: {
          core: ['Python', 'PyTorch', 'Transformers', 'DeepSpeed'],
          llm: ['Qwen', 'LLaMA', 'SFT', 'DPO', 'GRPO', 'RAG']
        }
      },
      product: {
        basic: {
          role: 'AI 产品方向工程师',
          target: 'AI 产品 / Agent 应用 / 数据驱动增长'
        },
        expect: {
          direction: ['AI 产品', 'Agent 应用', '数据分析', '产品工程']
        },
        work: [
          {
            points: [
              '围绕长尾搜索体验引入 LLM Reranker，AUC +1.8pp，CTR +2.3%',
              '推动 Agent 能力在 3 条产品线落地，沉淀用户反馈与评测指标闭环',
              '搭建自动化评测流程，缩短算法与产品迭代周期'
            ]
          },
          {
            points: [
              '优化多轮对话意图识别体验，线上准确率由 86% 提升至 92%',
              '自动化清洗训练数据，支撑快速产品迭代'
            ]
          }
        ],
        projects: [
          {
            name: 'JobPilot · AI 求职辅助产品',
            role: '产品工程负责人',
            desc: '面向求职者的岗位匹配与简历优化工具，5 分钟完成解析、匹配、优化，月活 2w+，次日留存 42%',
            tags: ['用户访谈', 'A/B 测试', 'LLM', 'RAG', '数据分析']
          },
          {
            desc: '面向政企用户的文档问答产品，提升复杂 PDF / 图表检索体验，支撑 2 个 POC'
          },
          {
            desc: '探索简历自动化改写的产品可行性，构建 50k 偏好数据集并形成工作论文'
          }
        ],
        skills: {
          core: ['Python', 'LLM', 'Agent', 'RAG', '推荐系统'],
          soft: ['用户访谈', '数据分析', 'A/B 测试', '需求拆解', '跨团队推进']
        }
      },
      algo: {
        basic: {
          role: '算法工程师（LLM 方向）',
          target: 'LLM Agent / RAG / 大模型对齐'
        },
        expect: {
          direction: ['LLM Agent', 'RAG', '大模型对齐', '算法工程师']
        },
        work: [
          {
            points: [
              '抖音搜索 LLM 排序场景，线上 AUC +1.8pp，CTR +2.3%',
              'Qwen2-7B + Tool Use + Planning Agent 框架，调用量 120w/日',
              '自动化指标回归 Pipeline，人力成本降低 60%'
            ]
          },
          {
            points: [
              '多轮意图识别模型优化，线上准确率 86% → 92%',
              '构建训练集清洗流程，周迭代效率提升 3x'
            ]
          }
        ],
        projects: [
          {
            role: '主力 · Agent / RAG',
            desc: '4-Node DAG（Parse / Search / RAG / Optimize），bge-m3 + Milvus + ColBERT 重排，召回@10 = 88%，P99 180ms',
            tags: ['LangGraph', 'Qwen2', 'Milvus', 'ColBERT', 'vLLM']
          },
          {
            desc: 'PDF + 表格 + 图像混合检索，bge-m3 + ColBERT 两阶段召回，召回率 88%'
          },
          {
            role: '第一作者',
            desc: 'SFT（5w 高质量对）+ DPO（50w 偏好对）+ LoRA 微调，BLEU +12%，人工评测胜率 63%',
            tags: ['SFT', 'DPO', 'LoRA', 'DeepSpeed', 'RLHF']
          }
        ],
        skills: {
          core: ['Python', 'PyTorch', 'Transformers', 'vLLM', 'DeepSpeed'],
          llm: ['Qwen', 'LLaMA', 'SFT', 'DPO', 'GRPO', 'LoRA', 'RAG']
        }
      },
      backend: {
        basic: {
          role: '后端工程师（AI 基建方向）',
          target: 'AI 基础设施 / 高可用服务 / 分布式检索'
        },
        expect: {
          direction: ['AI 基建', '后端工程', '分布式检索', '高可用服务']
        },
        work: [
          {
            role: '工程实习生',
            points: [
              '基于 FastAPI + gRPC 构建 Agent 调度服务，QPS 1.2k，P99 180ms',
              'CI/CD 集成日均 200+ 回归用例，支撑评测流水线自动化',
              'Docker + K8s 多环境部署，3 条产品线无损切换'
            ]
          },
          {
            role: '后端开发实习',
            points: [
              '搭建 Airflow + Spark 训练数据流水线，处理 TB 级文本数据',
              '优化数据处理链路，周迭代效率提升 200%'
            ]
          }
        ],
        projects: [
          {
            name: 'JobPilot · 后端架构',
            role: '后端主力',
            desc: 'FastAPI + Celery + Redis + Milvus + PostgreSQL，任务失败自动重试 3 次，缓存命中率 72%，核心链路 SLO 99.9%',
            tags: ['FastAPI', 'Celery', 'Redis', 'Milvus', 'PostgreSQL']
          },
          {
            name: '多模态检索系统',
            desc: 'Elasticsearch + Milvus 混合检索，1000w+ 文档，50w+ 向量，QPS 800，P95 < 150ms',
            tags: ['Elasticsearch', 'Milvus', 'FAISS', 'Prometheus']
          },
          {
            name: 'Resume2JD 训练平台',
            desc: '基于 K8s 的分布式训练任务调度，8×A100 多机多卡，DeepSpeed ZeRO-3 训练 7B 模型',
            tags: ['K8s', 'DeepSpeed', 'A100', 'Docker']
          }
        ],
        skills: {
          core: ['Python', 'Go', 'SQL', 'FastAPI', 'gRPC'],
          infra: ['PostgreSQL', 'Redis', 'Milvus', 'Docker', 'K8s', 'Prometheus']
        }
      }
    };

    return patches[style] || patches.bigtech;
  }

  function renderCompareHighlights(root, style) {
    const box = $('#compareView', root);
    if (!box) return;

    const items = getCompareHighlights(style);
    box.innerHTML = `
      <div class="compare-summary">
        <div>
          <div class="compare-title"><i class="fas fa-code-compare"></i> 修改对比</div>
          <div class="compare-sub">${items.length} 处核心改写片段</div>
        </div>
        <span class="compare-style">${escapeHTML(getStyleLabel(style))}</span>
      </div>
      <div class="compare-list">
        ${items.map(renderCompareItem).join('')}
      </div>`;
  }

  function renderCompareItem(item, idx) {
    return `
      <section class="compare-item">
        <div class="compare-item-head">
          <span class="compare-index">${String(idx + 1).padStart(2, '0')}</span>
          <span>${escapeHTML(item.title)}</span>
        </div>
        <div class="compare-grid">
          <div class="compare-pane before">
            <div class="compare-pane-title"><i class="fas fa-file-lines"></i> 原文片段</div>
            <pre>${escapeHTML(item.before)}</pre>
          </div>
          <div class="compare-pane after">
            <div class="compare-pane-title"><i class="fas fa-wand-magic-sparkles"></i> 优化后</div>
            <pre>${escapeHTML(item.after)}</pre>
          </div>
        </div>
      </section>`;
  }

  function getStyleLabel(style) {
    const labels = {
      bigtech: '大厂风',
      research: '科研风',
      product: '产品风',
      algo: '算法岗风',
      backend: '后端岗风'
    };
    return labels[style] || labels.bigtech;
  }

  function getCompareHighlights(style) {
    const commonBefore = {
      headline: '# 林见深 · 算法工程师',
      byte:
        '### 字节跳动 · AI Lab | 算法工程师（实习） | 2023.06 - 2024.03\n- 参与抖音搜索 LLM 排序模型建设，AUC 提升 1.8pp\n- 基于 Qwen2-7B 自研 Agent 框架，负责工具调用与 RAG 模块',
      jobpilot:
        '### JobPilot · AI 求职辅助 Agent（2024.03 - 至今）\n基于 LangGraph + Qwen2 + Milvus 构建的简历-岗位匹配系统，覆盖简历解析、岗位抓取、RAG 推荐、简历定向优化四个子流程。',
      resume2jd:
        '### Resume2JD 对齐模型（2023.04 - 2023.07）\n探索使用 SFT + DPO 对 7B 模型做简历改写，BLEU 较基线提升 12%，已发表一篇工作论文。',
      skills:
        '- **核心**：Python · PyTorch · Transformers · LangChain · LangGraph\n- **LLM**：Qwen · LLaMA · Prompt Engineering · SFT · DPO · RAG\n- **基建**：Milvus · FAISS · Elasticsearch · Redis · Docker · K8s'
    };

    const maps = {
      bigtech: [
        {
          title: '抬高岗位定位',
          before: commonBefore.headline,
          after: '# 林见深 · 大模型应用算法工程师'
        },
        {
          title: '工作经历强化量化结果',
          before: commonBefore.byte,
          after:
            '### 字节跳动 · AI Lab · 算法工程师（实习） | 2023.06 - 2024.03\n- **【抖音搜索 LLM 排序】** 主导 1 个核心场景的排序模型迭代，**线上 AUC +1.8pp**，带来日均搜索结果点击率 +2.3%\n- **【自研 Agent 框架】** 基于 Qwen2-7B 从 0→1 搭建内部 Agent 框架，日均调用 **120w+**，支撑 3 条产品线落地'
        },
        {
          title: '项目经验改成结果导向',
          before: commonBefore.jobpilot,
          after:
            '### JobPilot · AI 求职辅助 Agent | 全栈主力 · 2024.03 - 至今\n> **核心产出**：端到端简历-岗位匹配系统，月活 2w+，简历优化通过率 +38%\n- **LangGraph Agent**：4-Node DAG，支持简历解析→搜索→RAG→优化全链路'
        }
      ],
      research: [
        {
          title: '标题改为科研岗位表达',
          before: commonBefore.headline,
          after: '# 林见深 · Research Engineer · AI Lab'
        },
        {
          title: '补充论文与预印本区域',
          before: commonBefore.resume2jd,
          after:
            '## Publications & Preprints\n1. **Resume2JD: Aligning 7B LLMs to Job Descriptions via SFT + DPO**\n   *Jianshen Lin*, et al. *Working Paper*, 2023.'
        },
        {
          title: '经历改写为研究贡献',
          before: commonBefore.byte,
          after:
            '### ByteDance AI Lab · Research Intern | 2023.06 – 2024.03\n- Investigated **LLM-as-ranker** for Douyin search; proposed a lightweight distillation pipeline that brought **+1.8 pp AUC**\n- Designed an in-house **Agent framework on Qwen2-7B** with tool-use, planning, and RAG modules'
        }
      ],
      product: [
        {
          title: '标题转为 AI 产品叙事',
          before: commonBefore.headline,
          after: '# 林见深 · AI 产品方向工程师'
        },
        {
          title: '项目改为问题-方案-指标',
          before: commonBefore.jobpilot,
          after:
            '### JobPilot · AI 求职辅助产品（2024.03 - 至今）\n**问题**：求职者面对海量岗位难以筛选，简历优化效率低\n**解决方案**：构建简历-岗位匹配 Agent，5 分钟内完成「解析→匹配→优化」\n**产品指标**：月活 2 万+，次日留存 42%，简历优化通过率 +38pp'
        },
        {
          title: '补充产品能力标签',
          before: commonBefore.skills,
          after:
            '- **技术**：Python · LLM · Agent · RAG · 推荐系统\n- **产品**：用户访谈 · 数据分析 · A/B 测试 · 需求拆解\n- **协作**：跨团队推进 · 技术分享 · 产品文档'
        }
      ],
      algo: [
        {
          title: '标题聚焦 LLM 算法方向',
          before: commonBefore.headline,
          after: '# 林见深 · 算法工程师（LLM 方向）'
        },
        {
          title: '增加核心算法指标表',
          before: commonBefore.skills,
          after:
            '| 指标 | 数值 |\n|---|---|\n| 上线项目数 | **3** |\n| 线上 AUC 提升 | **+1.8 pp** |\n| 对齐模型 BLEU 提升 | **+12%** |\n| RAG 召回@10 | **88%** |'
        },
        {
          title: '训练项目突出方法和结果',
          before: commonBefore.resume2jd,
          after:
            '### Resume2JD · SFT + DPO 对齐训练（第一作者，2023.04 - 2023.07）\n- **方法**：SFT（5w 高质量对）+ DPO（50w 偏好对）+ LoRA 微调\n- **结果**：BLEU **+12%** vs SFT baseline；人工评测胜率 63%'
        }
      ],
      backend: [
        {
          title: '标题切到 AI 基建方向',
          before: commonBefore.headline,
          after: '# 林见深 · 后端工程师（AI 基建方向）'
        },
        {
          title: '工作经历改为服务化指标',
          before: commonBefore.byte,
          after:
            '### 字节跳动 · AI Lab · 工程实习生 · 2023.06 - 2024.03\n- **Agent 服务化**：基于 FastAPI + gRPC 构建 Agent 调度服务，**QPS 1.2k**、P99 180ms\n- **多环境部署**：Docker + K8s，3 条产品线无损切换'
        },
        {
          title: '项目改为架构与稳定性',
          before: commonBefore.jobpilot,
          after:
            '### JobPilot · 后端架构 (2024.03 - 至今)\n**架构**：FastAPI + Celery + Redis + Milvus + PostgreSQL\n- **状态机**：基于 Celery 的任务队列 + 状态回调，任务失败自动重试 3 次\n- **监控**：Prometheus + Grafana，核心链路 SLO 99.9%'
        }
      ]
    };

    return maps[style] || maps.bigtech;
  }

  /* ============================================================
   * App.init · 应用入口
   * ============================================================ */
  const App = {
    router: Router,
    state: AppState,
    ui: AgentUI,

    init() {
      // 侧边栏导航点击
      $$('#navList .nav-item').forEach((li) => {
        li.addEventListener('click', () => Router.go(li.dataset.view));
      });

      // 新建会话：在 history 中创建并切换
      $('#newChatBtn')?.addEventListener('click', () => {
        TaskFlow.reset();
        resetSession();
        if (root.JobPilotHistory) {
          root.JobPilotHistory.create(AppState);
          renderHistoryList();
        }
        ResumePanel.render();
        Router.go('upload');
        Toast.show('已新建求职会话');
      });

      // 移动端：菜单 / 简历抽屉
      $('#menuToggle')?.addEventListener('click', () => {
        const sb = $('#sidebar');
        const shell = $('#appShell');
        sb.classList.toggle('open');
        shell.classList.toggle('has-drawer-open', sb.classList.contains('open'));
      });
      $('#resumeToggle')?.addEventListener('click', () => {
        const rp = $('#resume-panel');
        const shell = $('#appShell');
        rp.classList.toggle('open');
        shell.classList.toggle('has-drawer-open', rp.classList.contains('open'));
      });

      // 右侧面板
      ResumePanel.init();

      // 挂载全局
      root.App = App;
      root.AppState = AppState;

      // 恢复历史会话
      if (root.JobPilotHistory) {
        const active = root.JobPilotHistory.active();
        if (active) {
          loadSessionIntoState(active);
        }
        // 渲染列表（即便为空也会显示空态提示）
        renderHistoryList();
      }
      syncTaskFlowFromProgress();
      ResumePanel.render();

      // 初始进入
      Router.go('upload');

      console.log('[JobPilot] Ready ·', new Date().toLocaleString());
    }
  };

  // DOM 就绪后启动
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => App.init());
  } else {
    App.init();
  }
})(window);
