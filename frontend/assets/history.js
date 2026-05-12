/**
 * JobPilot · 本地会话历史
 *
 * 功能：
 *   - 在 localStorage 中维护一个会话列表（每条会话保存自己的 AppState 快照）
 *   - 侧边栏「会话历史」实时渲染，点击即切换 / 恢复
 *   - 顶部「新建求职会话」按钮 → 创建一条新会话并切换
 *   - 每次关键状态变化（解析完成 / 搜索完成 / RAG 完成 / 优化完成）→ 自动持久化
 *
 * 存储 schema（key 前缀来自 JOBPILOT_CONFIG.storagePrefix）：
 *   ${prefix}sessions  : Array<Session>
 *   ${prefix}activeId  : string | null
 *
 * Session：
 *   {
 *     id, title, createdAt, updatedAt,
 *     resumeJSON, resumeMD, optimizedStyle, selectedStyle,
 *     progress, jobs, recommendations
 *   }
 *
 * 后端就绪后，可把 load/save/list/remove 改成调用 /sessions 接口，
 * 上层调用方（app.js）无需改动。
 */
(function (root) {
  'use strict';

  const PREFIX = (root.JOBPILOT_CONFIG?.storagePrefix) || 'jobpilot.';
  const KEY_LIST = PREFIX + 'sessions';
  const KEY_ACTIVE = PREFIX + 'activeId';
  const MAX_SESSIONS = 50;

  function uid() {
    return 'sess_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }

  function readList() {
    try {
      const raw = localStorage.getItem(KEY_LIST);
      const arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch (e) {
      console.warn('[History] 读取失败', e);
      return [];
    }
  }

  function writeList(list) {
    try {
      // 按 updatedAt 倒序，超量截断
      const sorted = [...list].sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
      if (sorted.length > MAX_SESSIONS) sorted.length = MAX_SESSIONS;
      localStorage.setItem(KEY_LIST, JSON.stringify(sorted));
    } catch (e) {
      // 多半是容量超限，简单容错
      console.warn('[History] 写入失败（可能容量超限）', e);
    }
  }

  function getActiveId() {
    return localStorage.getItem(KEY_ACTIVE);
  }
  function setActiveId(id) {
    if (id) localStorage.setItem(KEY_ACTIVE, id);
    else localStorage.removeItem(KEY_ACTIVE);
  }

  /** 从 AppState 抽取需要持久化的字段 */
  function snapshotFromState(state) {
    return {
      resumeJSON: state.resumeJSON || null,
      resumeMD: state.resumeMD || '',
      optimizedStyle: state.optimizedStyle || null,
      selectedStyle: state.selectedStyle || 'bigtech',
      progress: state.progress
        ? { ...state.progress }
        : { upload: false, search: false, rag: false, optimize: false },
      jobs: state._jobs || [],
      recommendations: state._recommendations || []
    };
  }

  /** 反向：把会话快照写回 AppState（不含 agentMemory，由 app.js 自行处理） */
  function applyToState(state, sess) {
    state.resumeJSON = sess.resumeJSON || null;
    state.resumeJSONPrev = null;
    state.resumeMD = sess.resumeMD || '';
    state.resumeMDPrev = '';
    state.optimizedStyle = sess.optimizedStyle || null;
    state.selectedStyle = sess.selectedStyle || 'bigtech';
    state.progress = sess.progress
      ? { ...sess.progress }
      : { upload: false, search: false, rag: false, optimize: false };
    state._jobs = sess.jobs || [];
    state._recommendations = sess.recommendations || [];
  }

  /** 由当前 state 推断一个友好的标题 */
  function deriveTitle(state) {
    const name = state?.resumeJSON?.basic?.name;
    const role = state?.resumeJSON?.basic?.role;
    if (name && role) return `${name} · ${role}`;
    if (name) return name + ' 的求职会话';
    return '新求职会话 · ' + new Date().toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  }

  const History = {
    /** 列表 */
    list() {
      return readList();
    },

    /** 当前激活会话 id */
    activeId() {
      return getActiveId();
    },

    /** 当前激活会话对象 */
    active() {
      const id = getActiveId();
      if (!id) return null;
      return readList().find((s) => s.id === id) || null;
    },

    /** 创建并激活一条新会话 */
    create(initialState) {
      const id = uid();
      const now = Date.now();
      const sess = {
        id,
        title: deriveTitle(initialState || {}),
        createdAt: now,
        updatedAt: now,
        ...snapshotFromState(initialState || {})
      };
      const list = readList();
      list.unshift(sess);
      writeList(list);
      setActiveId(id);
      return sess;
    },

    /** 切换激活会话；返回该会话快照 */
    setActive(id) {
      const list = readList();
      const sess = list.find((s) => s.id === id);
      if (!sess) return null;
      setActiveId(id);
      return sess;
    },

    /** 把当前 AppState 持久化到激活会话（自动维护 updatedAt / title） */
    save(state) {
      const id = getActiveId();
      if (!id) return null;
      const list = readList();
      const idx = list.findIndex((s) => s.id === id);
      if (idx < 0) return null;
      const old = list[idx];
      const merged = {
        ...old,
        ...snapshotFromState(state),
        updatedAt: Date.now()
      };
      // 只有当用户已上传简历，才用解析后的姓名/角色更新标题；否则保留原标题
      if (state?.resumeJSON?.basic?.name) merged.title = deriveTitle(state);
      list[idx] = merged;
      writeList(list);
      return merged;
    },

    /** 删除一条会话 */
    remove(id) {
      let list = readList();
      list = list.filter((s) => s.id !== id);
      writeList(list);
      if (getActiveId() === id) {
        const next = list[0];
        setActiveId(next ? next.id : null);
        return next || null;
      }
      return null;
    },

    /** 重命名 */
    rename(id, title) {
      const list = readList();
      const sess = list.find((s) => s.id === id);
      if (!sess) return null;
      sess.title = title;
      sess.updatedAt = Date.now();
      writeList(list);
      return sess;
    },

    /** 把当前 AppState 应用到指定会话快照（用于点击切换会话时） */
    applyToState
  };

  root.JobPilotHistory = History;
})(window);
