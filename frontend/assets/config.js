/**
 * JobPilot · 全局配置
 *
 * 这里集中维护：
 *   - mock          是否使用前端 Mock（无后端时默认开启；后端就绪后改为 false）
 *   - baseUrl       REST API 根路径（与同事约定的 FastAPI 地址）
 *   - sseBaseUrl    SSE 流式接口根路径（如不同则单独配置）
 *   - timeoutMs     单次请求超时（毫秒）
 *   - storagePrefix localStorage 命名空间
 *
 * 运行时可以通过 URL 参数即时覆盖，方便联调：
 *   index.html?mock=0          → 强制走真实后端
 *   index.html?mock=1          → 强制走 Mock
 *   index.html?api=https://x   → 临时切换 baseUrl
 */
(function (root) {
  'use strict';

  const DEFAULTS = {
    mock: true,                 // ⬅️ 后端联调时改为 false
    baseUrl: '/api/v1',         // ⬅️ 真实后端地址
    sseBaseUrl: '/api/v1',      // SSE 路径前缀（一般同 baseUrl）
    timeoutMs: 60000,           // 单请求超时
    storagePrefix: 'jobpilot.'  // localStorage key 前缀
  };

  // URL 参数覆盖
  const url = new URLSearchParams(root.location.search);
  if (url.has('mock')) DEFAULTS.mock = url.get('mock') !== '0';
  if (url.has('api')) {
    DEFAULTS.baseUrl = url.get('api');
    DEFAULTS.sseBaseUrl = url.get('api');
  }

  // 允许在 index.html 内通过 <script>window.JOBPILOT_CONFIG={...}</script> 提前覆盖
  const userCfg = root.JOBPILOT_CONFIG || {};
  root.JOBPILOT_CONFIG = Object.assign({}, DEFAULTS, userCfg);

  // 控制台一目了然地打印当前模式
  console.info(
    `[JobPilot] mode=${root.JOBPILOT_CONFIG.mock ? 'MOCK' : 'REAL'} · baseUrl=${root.JOBPILOT_CONFIG.baseUrl}`
  );
})(window);
