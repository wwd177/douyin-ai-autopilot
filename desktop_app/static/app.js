(() => {
  "use strict";

  const state = {
    runs: [],
    filterStatus: "all",
    selectedRunId: null,
    activeVideoVariant: "packaged", // "packaged" | "source"
    phoneSimMode: false,
    coverStyleDraft: "none",
    editTags: [],
    presets: {
      bgm_presets: [
        { id: "cyber_neon", name: "赛博霓虹夜雨 · Synthwave", mood: "科技 / 赛博" },
        { id: "healing_piano", name: "深夜治愈微光 · Lo-Fi Ambient", mood: "治愈 / 温柔" },
        { id: "upbeat_tech", name: "科技节奏律动 · Electro Pulse", mood: "节奏 / 展示" },
        { id: "epic_cinematic", name: "史诗大片弦音 · Cinematic Rise", mood: "大片 / 震撼" },
      ],
      cover_styles: [
        { id: "none", name: "纯享原画" },
        { id: "cyber", name: "霓虹赛博" },
        { id: "gold", name: "黑金爆款" },
        { id: "cinema", name: "电影独白" },
        { id: "warm", name: "治愈贴纸" },
      ],
      recommended_hashtags: [
        "AIGC", "vibecoding", "赛博朋克", "视觉艺术", "霓虹雨夜", "深夜治愈", "AI动画", "数字艺术",
      ],
    },
    systemCheck: null,
    douyinOverview: null,
    mediaCacheBust: Date.now(),
    lastRunsDigest: null,
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function mediaUrl(absPath, ver = null) {
    if (!absPath) return "";
    const v = ver != null && Number(ver) > 0 ? ver : state.mediaCacheBust;
    return `/api/media?path=${encodeURIComponent(absPath)}&v=${v}`;
  }

  function showToast(message, isError = false) {
    const box = $("toastContainer");
    const el = document.createElement("div");
    el.className = `toast ${isError ? "toast-err" : ""}`;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3800);
  }

  async function _parseJsonResponse(resp) {
    const raw = await resp.text();
    let parsed = null;
    if (raw) {
      try {
        parsed = JSON.parse(raw);
      } catch (_err) {
        parsed = null;
      }
    }
    if (!resp.ok && !parsed) {
      throw new Error(`HTTP ${resp.status}: ${(raw || resp.statusText || "请求失败").slice(0, 160)}`);
    }
    if (parsed !== null) {
      return parsed;
    }
    throw new Error(`服务返回了非 JSON 响应 (HTTP ${resp.status})`);
  }

  async function apiGet(url) {
    const resp = await fetch(url, { cache: "no-store" });
    return await _parseJsonResponse(resp);
  }

  async function apiPost(url, body = {}) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return await _parseJsonResponse(resp);
  }

  function copyToClipboard(text, okMsg = "已复制到剪贴板") {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        () => showToast(okMsg),
        () => fallbackCopy(text, okMsg)
      );
    } else {
      fallbackCopy(text, okMsg);
    }
  }

  function fallbackCopy(text, okMsg) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    showToast(okMsg);
  }

  // ==================== 状态徽章 ====================
  function statusBadgeHtml(run) {
    const rs = String(run.review_status || "").toLowerCase();
    const st = String(run.status || "").toUpperCase();
    if (rs === "published" || st === "PUBLISHED") return `<span class="pill pill-ok">已发布上线</span>`;
    if (rs === "approved" || st === "APPROVED_TO_PUBLISH") return `<span class="pill pill-ok">✅ 已批准待发</span>`;
    if (rs === "needs_revision" || st === "NEEDS_REVISION") return `<span class="pill pill-warn">✏️ 需返工修改</span>`;
    if (rs === "blocked" || st.includes("BLOCKED")) return `<span class="pill pill-warn">待人工确认</span>`;
    if (st === "PENDING_APPROVAL") return `<span class="pill pill-info">待审片批准</span>`;
    if (st === "DRY_RUN_READY") return `<span class="pill pill-info">演练预检通过</span>`;
    if (st === "MANUAL_CHECK_READY") return `<span class="pill pill-info">待审 · 本地包</span>`;
    if (st.includes("FAIL") || st.includes("REJECT")) return `<span class="pill pill-err">门禁拦截</span>`;
    return `<span class="pill pill-muted">${escapeHtml(st || "待审")}</span>`;
  }

  function dbToMeterPercent(meanDb) {
    if (meanDb == null || Number.isNaN(Number(meanDb))) return 0;
    const clamped = Math.max(-65, Math.min(0, Number(meanDb)));
    return Math.round(((clamped + 65) / 65) * 100);
  }

  function switchTab(tabName) {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabName}`);
    });
  }

  // ==================== 预设与环境自检 ====================
  async function loadPresets() {
    try {
      const res = await apiGet("/api/presets");
      if (res.ok) state.presets = res;
    } catch (_err) {
      // 使用内置兜底预设
    }
  }

  async function loadSystemCheck() {
    try {
      const data = await apiGet("/api/system-check");
      state.systemCheck = data;
      renderHeaderBadges();
      renderSystemCheckGrid();
    } catch (err) {
      showToast(`环境检查失败：${err.message}`, true);
    }
  }

  function renderHeaderBadges() {
    const box = $("headerHealthBadges");
    const sys = state.systemCheck;
    const dy = state.douyinOverview;
    const pills = [];

    if (sys) {
      const okCount = sys.items.filter((i) => i.ok).length;
      pills.push(
        `<span class="pill ${sys.all_healthy ? "pill-ok" : "pill-warn"}">链路 ${okCount}/${sys.items.length} 就绪</span>`
      );
    }
    if (dy && dy.auth) {
      pills.push(
        `<span class="pill ${dy.auth.authenticated ? "pill-ok" : "pill-warn"}">抖音：${escapeHtml(dy.auth.nickname)} · ${
          dy.auth.authenticated ? "已授权" : "待续期"
        }</span>`
      );
    }
    box.innerHTML = pills.join("") || `<span class="pill pill-muted">加载中…</span>`;
  }

  function renderSystemCheckGrid() {
    const grid = $("systemCheckGrid");
    const sys = state.systemCheck;
    if (!sys || !sys.items) {
      grid.innerHTML = `<div class="muted-tip">暂无环境探测数据</div>`;
      return;
    }
    grid.innerHTML = sys.items
      .map(
        (item) => `
      <div class="sys-card">
        <div class="sys-card-top">
          <div class="sys-name">${escapeHtml(item.name)}</div>
          <span class="pill ${item.ok ? "pill-ok" : "pill-err"}">${item.ok ? "正常" : "异常"}</span>
        </div>
        <div class="sys-detail">${escapeHtml(item.detail)}</div>
        <div class="sys-path">${escapeHtml(item.path || "—")}</div>
      </div>`
      )
      .join("");
  }

  // ==================== TAB 1: 审片精修与审批队列 ====================
  function getFilteredRuns() {
    const flt = state.filterStatus;
    if (flt === "all") return state.runs;
    if (flt === "pending") return state.runs.filter((r) => r.review_status === "pending_review");
    return state.runs.filter((r) => r.review_status === flt);
  }

  async function loadRuns(preferRunId = null) {
    try {
      const data = await apiGet("/api/runs");
      state.runs = data.runs || [];
      $("runsCountBadge").textContent = String(state.runs.length);

      const visible = getFilteredRuns();
      if (preferRunId && state.runs.some((r) => r.run_id === preferRunId)) {
        state.selectedRunId = preferRunId;
      } else if (!state.selectedRunId || !visible.some((r) => r.run_id === state.selectedRunId)) {
        state.selectedRunId = visible.length > 0 ? visible[0].run_id : null;
      }
      renderRunsSidebar();
      renderSelectedRunDetail();
    } catch (err) {
      showToast(`读取运行记录失败：${err.message}`, true);
    }
  }

  function renderRunsSidebar() {
    const list = $("runsList");
    const visible = getFilteredRuns();
    if (!visible.length) {
      list.innerHTML = `<div class="muted-tip" style="padding:14px;text-align:center;">当前筛选下暂无批次<br/>可直接拖入视频或点击「生成演练样片」</div>`;
      return;
    }

    list.innerHTML = visible
      .map((run) => {
        const active = run.run_id === state.selectedRunId ? "active" : "";
        const dbStr = run.media.mean_volume_db != null ? `${run.media.mean_volume_db} dB` : "无音轨";
        return `
        <div class="run-item ${active}" data-run-id="${escapeHtml(run.run_id)}">
          <div class="run-item-top">
            ${statusBadgeHtml(run)}
            <button class="btn-danger-sm" data-delete-id="${escapeHtml(run.run_id)}" title="删除此运行目录">删除</button>
          </div>
          <div class="run-item-title" title="${escapeHtml(run.plan.title)}">${escapeHtml(run.plan.title)}</div>
          <div class="run-item-meta">
            <span>${escapeHtml(run.media.resolution || "—")} · ${escapeHtml(dbStr)}</span>
            <span>${escapeHtml(run.updated_at.slice(5, 16))}</span>
          </div>
        </div>`;
      })
      .join("");

    list.querySelectorAll(".run-item").forEach((el) => {
      el.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-delete-id]")) return;
        state.selectedRunId = el.dataset.runId;
        state.activeVideoVariant = "packaged";
        renderRunsSidebar();
        renderSelectedRunDetail();
      });
    });

    list.querySelectorAll("[data-delete-id]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        const rid = btn.dataset.deleteId;
        if (!confirm(`确定删除本地检查批次「${rid}」及其临时产物吗？`)) return;
        const res = await apiPost("/api/runs/delete", { run_id: rid });
        if (res.ok) {
          showToast(`已删除批次 ${rid}`);
          await loadRuns();
        } else {
          showToast(res.error || "删除失败", true);
        }
      });
    });
  }

  function buildResumeSlashCommand(run, overrideVisibility = null) {
    const vis = overrideVisibility || run.visibility_code || "public";
    const visLabel = vis === "private" ? "仅自己可见（私密实机测试）" : vis === "friends" ? "好友可见" : "公开直发";
    const schedPart = run.schedule_at ? `，定时发布时间 ${run.schedule_at}` : "";
    return `/douyin-autopilot 按已锁定的批次 resume_run_id="${run.run_id}" 直接接力发布到抖音账号「${run.account_nickname}」（可见性：${vis} / ${visLabel}${schedPart}），严格保留我在桌面台确认好的标题、简介、话题与双封面。`;
  }

  function renderSelectedRunDetail() {
    const container = $("runDetail");
    // 切换批次或重绘前先停止后台残留试听音频，并记住当前播放器进度防改文案闪黑归零
    const prevAudio = $("bgmPreviewAudio");
    if (prevAudio && !prevAudio.paused) {
      try {
        prevAudio.pause();
      } catch (_e) {}
    }
    const prevVideo = $("detailVideoPlayer");
    const prevRenderedRunId = container.dataset.renderedRunId || "";
    const prevVideoUrl = container.dataset.renderedVideoUrl || "";
    const prevVideoTime = prevVideo && !Number.isNaN(prevVideo.currentTime) ? prevVideo.currentTime : 0;

    const run = state.runs.find((r) => r.run_id === state.selectedRunId);
    if (!run) {
      container.dataset.renderedRunId = "";
      container.dataset.renderedVideoUrl = "";
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">🎬</div>
          <h3>当前没有选中的审片批次</h3>
          <p>直接将本地 MP4 视频<strong>拖拽进窗口任意位置</strong>即可导入，或点击下方生成 3 秒 1080p 有声样片体验全部精修功能。</p>
          <button class="btn btn-primary" id="btnEmptyGenerateDemoInner">🎬 立即生成 3 秒有声演练样片</button>
        </div>`;
      const btn = $("btnEmptyGenerateDemoInner");
      if (btn) btn.addEventListener("click", handleGenerateDemo);
      return;
    }

    const m = run.media;
    const c = run.checks;
    const p = run.plan;
    const cov = m.cover_overlay || { style: "none", title: "", subtitle: "" };
    state.coverStyleDraft = cov.style || "none";
    state.editTags = [...(p.hashtags || [])];

    const hasSource = Boolean(m.source_video_path && m.source_video_path !== m.video_path);
    const activeVideoPath =
      state.activeVideoVariant === "source" && hasSource ? m.source_video_path : m.video_path;
    const activeVideoVer =
      state.activeVideoVariant === "source" && hasSource ? m.source_video_ver : m.video_ver;
    const activeVideoUrl = mediaUrl(activeVideoPath, activeVideoVer);
    const posterPath = m.cover_3x4_path || m.cover_4x3_path;
    const posterVer = m.cover_3x4_path ? m.cover_3x4_ver : m.cover_4x3_ver;

    const sizePct = Math.min(100, Math.round((Number(m.video_size_mib || 0) / 45.0) * 100));
    const volPct = dbToMeterPercent(m.mean_volume_db);
    const tagsFormatted = (p.hashtags || []).map((t) => `#${t}`).join(" ");
    const c43SizeStr = m.cover_4x3_size ? `${m.cover_4x3_size[0]} × ${m.cover_4x3_size[1]}` : "未生成";
    const c34SizeStr = m.cover_3x4_size ? `${m.cover_3x4_size[0]} × ${m.cover_3x4_size[1]}` : "未生成";
    const schedInputVal = run.schedule_at ? run.schedule_at.replace(" ", "T") : "";
    const musicBarText = p.bgm_search_query
      ? `原声 · ${p.bgm_search_query}`
      : (m.bgm_mix && m.bgm_mix.bgm_source) || `${run.account_nickname} 创作的原声`;

    container.innerHTML = `
      <!-- 顶条摘要 -->
      <div class="detail-banner">
        <div>
          <h2 class="detail-title">${escapeHtml(p.title)}</h2>
          <div class="detail-meta-row">
            ${statusBadgeHtml(run)}
            <span class="pill pill-muted">${escapeHtml(run.mode)}</span>
            ${run.world ? `<span class="pill pill-ok">🌍 世界：${escapeHtml(run.world_name || run.world)}</span>` : ""}
            ${run.shot_count ? `<span class="pill pill-ok">🎞️ ${escapeHtml(run.shot_count)}景别总谱${run.selected_closeups && run.selected_closeups.primary_name ? ` · 特写：${escapeHtml(run.selected_closeups.primary_name.split(" · ")[0])}` : ""}</span>` : ""}
            ${run.narrative_arc ? `<span class="pill pill-muted">🎭 结局弧：${escapeHtml(run.narrative_arc)}</span>` : ""}
            ${run.director_style ? `<span class="pill pill-ok">🎬 导演：${escapeHtml(run.director_style)}</span>` : ""}
            <span class="pill ${c.human_copy_ok ? "pill-ok" : "pill-err"}" title="${escapeHtml(c.human_copy_summary || "")}">✍️ 真人度 ${escapeHtml(c.human_copy_score != null ? c.human_copy_score : "—")}/100</span>
            <span>账号：<strong>${escapeHtml(run.account_nickname)}</strong></span>
            <span>· 可见性：${escapeHtml(run.visibility)}</span>
            <span>· ${escapeHtml(c.schedule_hint || "立即发布")}</span>
            <span>· 批次：<code>${escapeHtml(run.run_id)}</code></span>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-secondary" id="btnOpenRunFolder">📂 打开目录</button>
          <button class="btn btn-secondary" id="btnCopyFullCopy">📋 复制文案</button>
        </div>
      </div>

      <!-- 审批流与 AI 接力操控栏 -->
      <div class="approval-bar">
        <div class="approval-bar-top">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <strong>🚦 审片审批与 AI 接力发布</strong>
            ${
              c.all_hard_gates_ok
                ? `<span class="pill pill-ok">全部硬门禁绿灯 · 可随时放行</span>`
                : `<span class="pill pill-err">存在未通过硬门禁 · 请先在下方一键修复</span>`
            }
          </div>
          <div class="approval-actions">
            <button class="btn btn-primary" id="btnAutoPublishNow" title="v4.0 零文件上传确认弹窗直接推送至抖音创作者中心并自动验收截图（带 SHA-256 防重发护栏）">
              ⚡ 一键无人值守直发 (${escapeHtml(run.visibility || "公开")})
            </button>
            <button class="btn btn-secondary" id="btnAuditRunNow" title="v4.0 3 秒执行黑屏/冻帧/真音乐/响度全维质检并生成 5 幕+双封面一图流接触表">
              🔍 全维质检接触表
            </button>
            <button class="btn btn-secondary" id="btnVerifyPublishNow" title="完成短信/扫码安全验证后一键核验内容管理页、清理旧私密测试稿并归档截图">
              ✅ 验证后核验归档
            </button>
            <button class="btn btn-success" id="btnApproveRun" ${c.all_hard_gates_ok ? "" : "title='建议先修复红色门禁项'"}>
              ✅ 批准发布
            </button>
            <button class="btn btn-secondary" id="btnCopyResumeCmd" title="复制后发给 AI，按本批次锁定的封面与文案精准直发">
              🚀 复制 AI 指令
            </button>
            <button class="btn btn-secondary" id="btnCopyPrivateCmd" title="复制仅自己可见私密测试发布指令">
              🔒 私密指令
            </button>
            <button class="btn btn-secondary" id="btnExportJyDraft" title="0.1 秒绕过 GUI 直接写入本机剪映草稿箱（含视频轨与字幕轨）">
              ✂️ 0.1s 发至剪映草稿箱
            </button>
          </div>
        </div>
        <div class="revision-row">
          <input type="text" id="inputReviewNote" value="${escapeHtml(run.review_note || "")}" placeholder="如果需要 AI 返工，在这里写一句修改意见（例如：标题更有悬念感，BGM 换成治愈钢琴）…" />
          <button class="btn btn-warn" id="btnMarkRevision">✏️ 标记需修改并保存批注</button>
        </div>
      </div>

      ${run.note ? `<div class="notice-banner" style="margin:0;border-color:rgba(37,244,238,0.3);background:rgba(37,244,238,0.08);color:#cffafe;">💡 ${escapeHtml(run.note)}</div>` : ""}

      <!-- 播放器（支持真机遮罩 + 抓帧） + 6 项硬门禁灯牌 -->
      <div class="media-gates-grid">
        <div class="card">
          <div class="card-header" style="margin-bottom:10px;">
            <h3>🎬 成片播放器 &amp; 真机预览</h3>
            <span class="pill pill-info">${escapeHtml(m.resolution || "—")} · ${escapeHtml(m.duration_sec)}s</span>
          </div>
          <div class="video-stage ${state.phoneSimMode ? "phone-sim-active" : ""}" id="videoStageBox">
            <div class="phone-bezel">
              ${
                activeVideoPath
                  ? `<video id="detailVideoPlayer" controls preload="metadata" ${
                      posterPath
                        ? `poster="${mediaUrl(posterPath, posterVer)}"`
                        : ""
                    } src="${activeVideoUrl}"></video>`
                  : `<div class="muted-tip">当前批次无视频文件</div>`
              }
              ${
                state.phoneSimMode && activeVideoPath
                  ? `<div class="douyin-sim-overlay">
                      <div class="dy-sim-top">
                        <span>关注</span>
                        <span>商城</span>
                        <span class="dy-tab-on">推荐</span>
                      </div>
                      <div class="dy-sim-body">
                        <div class="dy-sim-left">
                          <div class="dy-sim-author">@${escapeHtml(run.account_nickname)}</div>
                          <div class="dy-sim-caption">${escapeHtml(p.caption_body || p.title)} ${escapeHtml(tagsFormatted)}</div>
                          <div class="dy-sim-music">♪ ${escapeHtml(musicBarText)}</div>
                        </div>
                        <div class="dy-sim-right">
                          <div class="dy-sim-avatar">玉</div>
                          <div class="dy-sim-icon"><span>♥</span><span>1.2w</span></div>
                          <div class="dy-sim-icon"><span>💬</span><span>368</span></div>
                          <div class="dy-sim-icon"><span>★</span><span>892</span></div>
                          <div class="dy-sim-icon"><span>↗</span><span>转发</span></div>
                        </div>
                      </div>
                    </div>`
                  : ""
              }
            </div>
          </div>
          <div class="video-toolbar">
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button class="btn ${state.phoneSimMode ? "btn-primary" : "btn-secondary"}" id="btnTogglePhoneSim">
                📱 ${state.phoneSimMode ? "退出真机遮罩" : "抖音真机遮罩"}
              </button>
              <button class="btn btn-secondary" id="btnGrabCurrentFrame" ${activeVideoPath ? "" : "disabled"} title="截取当前播放进度所在画面重制 4:3 & 3:4 双封面">
                📸 抓当前帧做封面
              </button>
            </div>
            <div style="display:flex;gap:6px;">
              ${
                hasSource
                  ? `<button class="btn btn-ghost" id="btnSwitchVariant">${state.activeVideoVariant === "packaged" ? "看原母带" : "看上传片"}</button>`
                  : ""
              }
              ${activeVideoPath ? `<button class="btn btn-ghost" id="btnLocateVideo">定位</button>` : ""}
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header" style="margin-bottom:10px;">
            <h3>🛡️ 发布前六项硬门禁体检</h3>
            <span class="pill ${c.all_hard_gates_ok ? "pill-ok" : "pill-warn"}">
              ${c.all_hard_gates_ok ? "全部绿灯通过" : "存在待修复项"}
            </span>
          </div>

          <div class="gates-grid">
            <div class="gate-tile ${c.audio_ok && c.bgm_musical_ok !== false ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>静音 &amp; 真音乐谐波门禁</span>
                <span class="pill ${c.audio_ok && c.bgm_musical_ok !== false ? "pill-ok" : "pill-err"}">${!c.audio_ok ? "静音拦截" : (c.bgm_musical_ok === false ? "仅底噪拦截" : "真音乐通过")}</span>
              </div>
              <div class="gate-value">${m.mean_volume_db != null ? `${m.mean_volume_db} dB` : "无音轨"}</div>
              <div class="meter-track"><div class="meter-fill ${c.audio_ok && c.bgm_musical_ok !== false ? "meter-ok" : "meter-err"}" style="width:${volPct}%"></div></div>
              <div class="gate-sub">峰值：${m.max_volume_db != null ? `${m.max_volume_db} dB` : "—"}${m.tonal_score != null ? ` · 谐波分 ${m.tonal_score}` : ""}${m.bgm_mix && m.bgm_mix.bgm_source ? ` · ${escapeHtml(m.bgm_mix.bgm_source)}` : ""}</div>
            </div>

            <div class="gate-tile ${c.size_ok ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>沙箱体积门禁 (≤ 45 MiB)</span>
                <span class="pill ${c.size_ok ? "pill-ok" : "pill-err"}">${c.size_ok ? "合规" : "超限"}</span>
              </div>
              <div class="gate-value">${m.video_size_mib} MiB</div>
              <div class="meter-track"><div class="meter-fill ${c.size_ok ? "meter-ok" : "meter-err"}" style="width:${sizePct}%"></div></div>
              <div class="gate-sub">封装模式：${escapeHtml(m.transcode_mode || "—")}</div>
            </div>

            <div class="gate-tile ${c.title_ok ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>标题字数 (≤ 30 字)</span>
                <span class="pill ${c.title_ok ? "pill-ok" : "pill-err"}">${c.title_ok ? "合规" : (c.title_len === 0 ? "为空" : "超长")}</span>
              </div>
              <div class="gate-value">${c.title_len} / 30 字</div>
              <div class="gate-sub">下方编辑器实时计数修改</div>
            </div>

            <div class="gate-tile ${c.no_duplicate_title ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>标题 / 简介防重复</span>
                <span class="pill ${c.no_duplicate_title ? "pill-ok" : "pill-err"}">${c.no_duplicate_title ? "零重复" : "有重复"}</span>
              </div>
              <div class="gate-value">${c.no_duplicate_title ? "通过" : "需去重"}</div>
              <div class="gate-sub">避免简介重复标题降低推荐</div>
            </div>

            <div class="gate-tile ${c.cover_4x3_ok && c.cover_3x4_ok ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>双封面比例 (4:3 &amp; 3:4)</span>
                <span class="pill ${c.cover_4x3_ok && c.cover_3x4_ok ? "pill-ok" : "pill-err"}">${c.cover_4x3_ok && c.cover_3x4_ok ? "双全通过" : "异常"}</span>
              </div>
              <div class="gate-value">${escapeHtml(c43SizeStr)} / ${escapeHtml(c34SizeStr)}</div>
              <div class="gate-sub">花字样式：${escapeHtml(cov.style || "none")}</div>
            </div>

            <div class="gate-tile ${c.ascii_names_ok && c.schedule_ok ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>上传文件名与发布时机</span>
                <span class="pill ${c.ascii_names_ok && c.schedule_ok ? "pill-ok" : "pill-err"}">${c.ascii_names_ok && c.schedule_ok ? "安全合规" : "需检查"}</span>
              </div>
              <div class="gate-value">${escapeHtml(c.schedule_hint || "立即发布")}</div>
              <div class="gate-sub">${escapeHtml(m.browser_upload_filenames.video || "—")}</div>
            </div>

            <div class="gate-tile ${c.human_copy_ok ? "gate-ok" : "gate-err"}">
              <div class="gate-tile-head">
                <span>真人去 AI 味门禁 (≥ 85 分)</span>
                <span class="pill ${c.human_copy_ok ? "pill-ok" : "pill-err"}">${escapeHtml(c.human_copy_verdict || "—")}</span>
              </div>
              <div class="gate-value">${escapeHtml(c.human_copy_score != null ? c.human_copy_score : "—")} / 100</div>
              <div class="gate-sub">${escapeHtml((c.human_copy_summary || "文案自然克制").slice(0, 38))}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- 爆款花字双封面工坊 + 1:1 实时预览 -->
      <div class="card">
        <div class="card-header">
          <div>
            <h3>🖼️ 爆款双封面工坊（4:3 横封面 &amp; 3:4 竖封面实时花字压印）</h3>
            <p class="card-desc">选择模板、输入大字主标题或直接点播放器「抓当前帧做封面」，系统会自动在 4:3 与 3:4 各自安全区内防裁切排版。</p>
          </div>
        </div>

        <div class="studio-controls">
          <div class="style-pills" id="coverStylePills">
            ${(state.presets.cover_styles || [])
              .map(
                (st) => `
              <button type="button" class="style-pill ${state.coverStyleDraft === st.id ? "active" : ""}" data-cover-style="${escapeHtml(st.id)}">
                ${escapeHtml(st.name)}
              </button>`
              )
              .join("")}
          </div>

          <div class="form-cols-3">
            <div class="form-row">
              <label for="covTitleInput">封面花字主标题（可选）</label>
              <div class="input-with-btn">
                <input type="text" id="covTitleInput" value="${escapeHtml(cov.title || "")}" placeholder="如：凌晨四点的赛博雨夜" />
                <button class="btn btn-ghost" id="btnUsePlanTitleForCover" title="一键带入作品标题">带入标题</button>
              </div>
            </div>
            <div class="form-row">
              <label for="covSubInput">顶部胶囊副标题（可选）</label>
              <input type="text" id="covSubInput" value="${escapeHtml(cov.subtitle || "")}" placeholder="如：雪夜手绘 / 深夜随记（避免版本号黑话）" />
            </div>
            <div class="form-row">
              <label for="covTsInput">抽帧秒数（留空保持当前底图）</label>
              <input type="number" step="0.1" min="0" id="covTsInput" value="${m.cover_auto_timestamp_sec != null ? escapeHtml(m.cover_auto_timestamp_sec) : ""}" placeholder="例如 1.5" />
            </div>
          </div>

          <div class="action-row" style="padding-top:0;">
            <button class="btn btn-primary" id="btnApplyReframeCover">🎨 立即重绘 4:3 &amp; 3:4 双封面</button>
            <button class="btn btn-secondary" id="btnPickCustomCoverForRun">🖼️ 换自定义底图…</button>
          </div>
        </div>

        <div class="covers-row">
          <div class="cover-card">
            <div class="cover-card-head">
              <span>横封面 · 4:3（推荐流 / 搜索卡片）</span>
              <span class="pill ${c.cover_4x3_ok ? "pill-ok" : "pill-err"}">${escapeHtml(c43SizeStr)}</span>
            </div>
            <div class="cover-frame cover-frame-4x3" data-zoom-src="${escapeHtml(m.cover_4x3_path)}" data-zoom-ver="${escapeHtml(m.cover_4x3_ver || 0)}" data-zoom-title="横封面 4:3 (${escapeHtml(c43SizeStr)})">
              ${m.cover_4x3_path ? `<img src="${mediaUrl(m.cover_4x3_path, m.cover_4x3_ver)}" alt="4:3 横封面" />` : `<span class="muted-tip">无 4:3 封面</span>`}
            </div>
          </div>

          <div class="cover-card">
            <div class="cover-card-head">
              <span>竖封面 · 3:4（个人主页瀑布流）</span>
              <span class="pill ${c.cover_3x4_ok ? "pill-ok" : "pill-err"}">${escapeHtml(c34SizeStr)}</span>
            </div>
            <div class="cover-frame cover-frame-3x4" data-zoom-src="${escapeHtml(m.cover_3x4_path)}" data-zoom-ver="${escapeHtml(m.cover_3x4_ver || 0)}" data-zoom-title="竖封面 3:4 (${escapeHtml(c34SizeStr)})">
              ${m.cover_3x4_path ? `<img src="${mediaUrl(m.cover_3x4_path, m.cover_3x4_ver)}" alt="3:4 竖封面" />` : `<span class="muted-tip">无 3:4 封面</span>`}
            </div>
          </div>
        </div>
      </div>

      <!-- 秒级免版权 BGM 智能混音抽屉 -->
      <div class="card">
        <div class="card-header">
          <div>
            <h3>🎵 秒级智能配乐混音台（免开剪映 · 0.5 秒救活无声片）</h3>
            <p class="card-desc">试听并选用内置 4 套零版权风险立体声氛围曲风，或导入本地 MP3/WAV 音频一键无损合流并刷新分贝门禁。</p>
          </div>
        </div>

        <div class="studio-controls" style="margin-bottom:0;">
          <div class="form-row" style="margin-bottom:10px;padding:10px 12px;border-radius:10px;background:rgba(37,244,238,0.06);border:1px solid rgba(37,244,238,0.22);">
            <label for="smartBgmQueryInput">🔥 v3.0 智能搜抖音原曲 &amp; DSP 副歌高潮自动剪辑（自动同步挂载底部同名音乐卡）</label>
            <div class="input-with-btn">
              <input type="text" id="smartBgmQueryInput" value="${escapeHtml(p.bgm_search_query || "")}" placeholder="输入歌名和歌手，例如：浪人琵琶 胡66" />
              <button class="btn btn-primary" id="btnApplySmartBgm">🎵 智能搜歌并裁高潮混入</button>
            </div>
          </div>

          <div class="form-cols-2">
            <div class="form-row">
              <label for="mixPresetSelect">内置免版权立体声曲风</label>
              <div class="bgm-preview-row">
                <select id="mixPresetSelect" style="flex:1;">
                  ${(state.presets.bgm_presets || [])
                    .map(
                      (bp) => `<option value="${escapeHtml(bp.id)}" ${m.bgm_mix && m.bgm_mix.preset_id === bp.id ? "selected" : ""}>${escapeHtml(bp.name)}（${escapeHtml(bp.mood)}）</option>`
                    )
                    .join("")}
                </select>
                <button class="btn btn-secondary" id="btnPreviewBgmPreset">🎧 试听</button>
              </div>
              <audio id="bgmPreviewAudio" controls class="hidden" style="margin-top:6px;width:100%;"></audio>
            </div>

            <div class="form-row">
              <label for="mixLocalAudioInput">或使用本地自定义音乐（填写则优先于上方预设）</label>
              <div class="input-with-btn">
                <input type="text" id="mixLocalAudioInput" value="${escapeHtml((m.bgm_mix && m.bgm_mix.bgm_file) || "")}" placeholder="可选：选择本地 MP3 / WAV / M4A / FLAC" />
                <button class="btn btn-secondary" id="btnPickLocalBgm">选音频…</button>
              </div>
            </div>
          </div>

          <div class="form-cols-2">
            <div class="slider-group">
              <label><span>BGM 配乐音量</span><strong id="mixBgmVolVal">85%</strong></label>
              <input type="range" id="mixBgmVol" min="10" max="150" value="${Math.round(((m.bgm_mix && m.bgm_mix.bgm_volume) || 0.85) * 100)}" />
            </div>
            <div class="slider-group">
              <label><span>保留视频原声比例（0% = 纯替换为新 BGM）</span><strong id="mixOrigVolVal">0%</strong></label>
              <input type="range" id="mixOrigVol" min="0" max="120" value="${Math.round(((m.bgm_mix && m.bgm_mix.original_volume) || 0.0) * 100)}" />
            </div>
          </div>

          <div class="action-row" style="padding-top:0;">
            <button class="btn btn-primary" id="btnApplyMixBgm">🎵 一键混音并更新上传成片</button>
          </div>
        </div>
      </div>

      <!-- 所见即所得文案、话题、可见性与定时发布编辑器 -->
      <div class="card">
        <div class="card-header">
          <div>
            <h3>✍️ 文案、话题标签、可见性与定时发布即时编辑器</h3>
            <p class="card-desc">直接在这里润色 AI 生成的文案并点击保存，AI 智能体使用 <code>resume_run_id</code> 续发时将 100% 原样采用你的修改。</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-secondary" id="btnHumanizeRunCopy" title="基于 human-creator-craft 一键洗去机器腔与工程黑话">✨ 一键去 AI 味重写</button>
            <button class="btn btn-primary" id="btnSaveRunMeta">💾 保存文案与发布设置</button>
          </div>
        </div>

        ${
          c.risk_warnings && c.risk_warnings.length
            ? `<div class="risk-radar" style="margin-bottom:12px;">
                <strong>⚠️ 抖音敏感词 / 极限词合规雷达预警：</strong>
                <ul>${c.risk_warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>
              </div>`
            : ""
        }

        <div class="form-grid">
          <div class="form-row">
            <div class="copy-field-label">
              <label for="editTitleInput">作品标题（严格 ≤ 30 字）</label>
              <span class="pill ${c.title_ok ? "pill-ok" : "pill-err"}" id="editTitleCounter">${c.title_len} / 30 字</span>
            </div>
            <input type="text" id="editTitleInput" value="${escapeHtml(p.title)}" maxlength="45" />
          </div>

          <div class="form-row">
            <div class="copy-field-label">
              <label for="editCaptionInput">作品简介正文（严禁重复完整标题）</label>
              <div style="display:flex;gap:8px;align-items:center;">
                <span class="pill ${c.no_duplicate_title ? "pill-ok" : "pill-err"}" id="editDupBadge">${c.no_duplicate_title ? "零重复" : "包含重复标题"}</span>
                <button type="button" class="btn-link" id="btnDedupeCaption">一键去重</button>
              </div>
            </div>
            <textarea id="editCaptionInput" rows="3">${escapeHtml(p.caption_body || "")}</textarea>
          </div>

          <div class="form-row">
            <label>官方话题标签（上限 5 个，点击 × 移除或下方快捷添加）</label>
            <div class="tag-chips" id="editTagsChips"></div>
            <div class="input-with-btn" style="margin-top:6px;">
              <input type="text" id="editNewTagInput" placeholder="输入话题词后按回车或点击添加（无需输入 #）" />
              <button type="button" class="btn btn-secondary" id="btnAddNewTag">+ 添加标签</button>
            </div>
            <div class="suggest-tags" id="suggestTagsRow">
              ${(state.presets.recommended_hashtags || [])
                .map((t) => `<button type="button" class="suggest-tag-btn" data-add-tag="${escapeHtml(t)}">+#${escapeHtml(t)}</button>`)
                .join("")}
            </div>
          </div>

          <div class="form-cols-3">
            <div class="form-row">
              <label for="editVisibilitySelect">谁可以看（可见性）</label>
              <select id="editVisibilitySelect">
                <option value="public" ${run.visibility_code === "public" ? "selected" : ""}>公开（默认直发）</option>
                <option value="private" ${run.visibility_code === "private" ? "selected" : ""}>仅自己可见（私密测试）</option>
                <option value="friends" ${run.visibility_code === "friends" ? "selected" : ""}>好友可见</option>
              </select>
            </div>
            <div class="form-row">
              <label for="editScheduleInput">定时发布（留空=立即发布，需晚于当前 2 小时~14 天）</label>
              <input type="datetime-local" id="editScheduleInput" value="${escapeHtml(schedInputVal)}" />
            </div>
            <div class="form-row">
              <label for="editAccountInput">发布前核验账号昵称</label>
              <input type="text" id="editAccountInput" value="${escapeHtml(run.account_nickname)}" />
            </div>
          </div>

          <div class="form-cols-2">
            <div class="form-row">
              <label for="editMusicQueryInput">抖音底部官方音乐卡片关键词（可选）</label>
              <input type="text" id="editMusicQueryInput" value="${escapeHtml(p.bgm_search_query || "")}" placeholder="留空表示保留视频自有原声" />
            </div>
            <div class="form-row checkbox-align">
              <label class="checkbox-label">
                <input type="checkbox" id="editAiDeclCheck" ${p.is_ai_generated ? "checked" : ""} />
                <span>发布时勾选「内容由 AI 生成」平台合规声明</span>
              </label>
            </div>
          </div>

          ${
            m.manage_screenshot_path
              ? `<div>
                  <div class="copy-field-label"><span>抖音创作者后台发布核验截图</span></div>
                  <img class="screenshot-thumb" src="${mediaUrl(m.manage_screenshot_path, m.screenshot_ver)}" alt="创作者后台截图" data-zoom-src="${escapeHtml(m.manage_screenshot_path)}" data-zoom-ver="${escapeHtml(m.screenshot_ver || 0)}" data-zoom-title="抖音创作者后台发布核验截图" />
                </div>`
              : ""
          }
        </div>
      </div>
    `;

    // 记录本次渲染批次与视频版本，同批次仅改文案时不丢失原播放进度
    container.dataset.renderedRunId = run.run_id;
    container.dataset.renderedVideoUrl = activeVideoUrl;
    const nextVideo = $("detailVideoPlayer");
    if (
      nextVideo &&
      prevRenderedRunId === run.run_id &&
      prevVideoUrl &&
      prevVideoUrl === activeVideoUrl &&
      prevVideoTime > 0.05
    ) {
      const restorePos = () => {
        try {
          if (Number.isFinite(nextVideo.duration) && prevVideoTime < nextVideo.duration) {
            nextVideo.currentTime = prevVideoTime;
          }
        } catch (_e) {}
      };
      nextVideo.addEventListener("loadedmetadata", restorePos, { once: true });
    }

    // 同步初始音量滑杆读数
    const updateSliderLabels = () => {
      $("mixBgmVolVal").textContent = `${$("mixBgmVol").value}%`;
      $("mixOrigVolVal").textContent = `${$("mixOrigVol").value}%`;
    };
    updateSliderLabels();
    $("mixBgmVol").addEventListener("input", updateSliderLabels);
    $("mixOrigVol").addEventListener("input", updateSliderLabels);

    // 渲染可编辑话题胶囊
    const renderEditTags = () => {
      const box = $("editTagsChips");
      if (!state.editTags.length) {
        box.innerHTML = `<span class="muted-tip">暂无话题标签（建议添加 3~5 个）</span>`;
        return;
      }
      box.innerHTML = state.editTags
        .map(
          (t, idx) => `
        <span class="tag-chip tag-chip-removable">
          #${escapeHtml(t)}
          <button type="button" data-remove-tag-idx="${idx}" title="移除标签">×</button>
        </span>`
        )
        .join("");
      box.querySelectorAll("[data-remove-tag-idx]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const idx = Number(btn.dataset.removeTagIdx);
          state.editTags.splice(idx, 1);
          renderEditTags();
        });
      });
    };
    renderEditTags();

    const addTagValue = (raw) => {
      const clean = String(raw || "").trim().replace(/^#+/, "").replace(/\s+/g, "");
      if (!clean) return;
      if (state.editTags.includes(clean)) {
        showToast(`标签 #${clean} 已存在`);
        return;
      }
      if (state.editTags.length >= 5) {
        showToast("抖音最多建议 5 个官方话题标签", true);
        return;
      }
      state.editTags.push(clean);
      renderEditTags();
    };

    $("btnAddNewTag").addEventListener("click", () => {
      addTagValue($("editNewTagInput").value);
      $("editNewTagInput").value = "";
    });
    $("editNewTagInput").addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        addTagValue($("editNewTagInput").value);
        $("editNewTagInput").value = "";
      }
    });
    $("suggestTagsRow").querySelectorAll("[data-add-tag]").forEach((btn) => {
      btn.addEventListener("click", () => addTagValue(btn.dataset.addTag));
    });

    // 实时字数与重复检测
    const syncCopyLiveChecks = () => {
      const tVal = $("editTitleInput").value.trim();
      const cVal = $("editCaptionInput").value.trim();
      const counter = $("editTitleCounter");
      counter.textContent = `${tVal.length} / 30 字`;
      counter.className = `pill ${tVal.length >= 1 && tVal.length <= 30 ? "pill-ok" : "pill-err"}`;
      const noDup = Boolean(tVal) && !cVal.includes(tVal);
      const dupBadge = $("editDupBadge");
      dupBadge.textContent = noDup ? "零重复" : "包含重复标题";
      dupBadge.className = `pill ${noDup ? "pill-ok" : "pill-err"}`;
    };
    $("editTitleInput").addEventListener("input", syncCopyLiveChecks);
    $("editCaptionInput").addEventListener("input", syncCopyLiveChecks);
    $("btnDedupeCaption").addEventListener("click", () => {
      const tVal = $("editTitleInput").value.trim();
      if (tVal && $("editCaptionInput").value.includes(tVal)) {
        $("editCaptionInput").value = $("editCaptionInput").value.replace(tVal, "").trim();
        syncCopyLiveChecks();
        showToast("已从简介中移除重复标题，请点击保存");
      } else {
        showToast("当前简介已与标题零重复");
      }
    });

    // 保存文案与发布设置
    const saveMetadataPayload = async (extra = {}) => {
      const payload = {
        run_id: run.run_id,
        title: $("editTitleInput").value.trim(),
        caption_body: $("editCaptionInput").value.trim(),
        hashtags: state.editTags,
        visibility: $("editVisibilitySelect").value,
        schedule_at: $("editScheduleInput").value ? $("editScheduleInput").value.replace("T", " ") : "",
        account_nickname: $("editAccountInput").value.trim() || "MyCreator",
        bgm_search_query: $("editMusicQueryInput").value.trim(),
        is_ai_generated: $("editAiDeclCheck").checked,
        review_note: $("inputReviewNote").value.trim(),
        ...extra,
      };
      const res = await apiPost("/api/runs/update", payload);
      if (res.ok) {
        showToast(extra.review_status === "approved" ? "✅ 已批准该批次，可直接复制指令交由 AI 发布" : "已保存修改并刷新门禁状态");
        await loadRuns(run.run_id);
      } else {
        showToast(res.error || "保存失败", true);
      }
    };

    $("btnSaveRunMeta").addEventListener("click", () => saveMetadataPayload());
    $("btnApproveRun").addEventListener("click", () => saveMetadataPayload({ review_status: "approved" }));
    $("btnMarkRevision").addEventListener("click", () => saveMetadataPayload({ review_status: "needs_revision" }));

    const btnAutoPub = $("btnAutoPublishNow");
    if (btnAutoPub) {
      btnAutoPub.addEventListener("click", async () => {
        btnAutoPub.disabled = true;
        btnAutoPub.textContent = "⏳ 正在零弹窗无人值守直发…";
        try {
          const res = await apiPost("/api/runs/auto-publish", {
            run_id: run.run_id,
            visibility: $("editVisibilitySelect") ? $("editVisibilitySelect").value : run.visibility_code,
            headless: false,
            cleanup_old_private: true,
          });
          if (res.ok) {
            showToast(`🎉 ${(res.publish_result && res.publish_result.summary) || "发布成功并已截图核验！"}`);
            await loadRuns(run.run_id);
          } else {
            showToast(res.error || (res.publish_result && res.publish_result.reason) || "自动直发被拦截", true);
            await loadRuns(run.run_id);
          }
        } catch (err) {
          showToast(`自动直发异常：${err.message}`, true);
        } finally {
          btnAutoPub.disabled = false;
          btnAutoPub.textContent = `⚡ 一键无人值守直发 (${run.visibility || "公开"})`;
        }
      });
    }

    const btnAuditRun = $("btnAuditRunNow");
    if (btnAuditRun) {
      btnAuditRun.addEventListener("click", async () => {
        btnAuditRun.disabled = true;
        btnAuditRun.textContent = "⏳ 全维质检中…";
        try {
          const res = await apiPost("/api/runs/audit", { run_id: run.run_id, generate_artifacts: true });
          if (res.ok) {
            showToast(`🔍 质检判定 ${res.verdict} (${res.score}/100) · ${res.summary}`);
            if (res.contact_sheet_path) {
              openLightbox(res.contact_sheet_path, Date.now(), `全维质检接触表 · ${res.verdict} (${res.score}/100)`);
            }
          } else {
            showToast(res.error || "质检失败", true);
          }
        } catch (err) {
          showToast(`质检异常：${err.message}`, true);
        } finally {
          btnAuditRun.disabled = false;
          btnAuditRun.textContent = "🔍 全维质检接触表";
        }
      });
    }

    const btnVerifyPub = $("btnVerifyPublishNow");
    if (btnVerifyPub) {
      btnVerifyPub.addEventListener("click", async () => {
        btnVerifyPub.disabled = true;
        btnVerifyPub.textContent = "⏳ 核验管理页…";
        try {
          const res = await apiPost("/api/runs/verify-publish", {
            run_id: run.run_id,
            cleanup_old_private: true,
          });
          if (res.ok) {
            showToast(`✅ ${(res.verify_result && res.verify_result.summary) || "内容管理页核验通过并已归档！"}`);
            await loadRuns(run.run_id);
          } else {
            showToast(res.error || (res.verify_result && res.verify_result.reason) || "核验未通过", true);
          }
        } catch (err) {
          showToast(`核验异常：${err.message}`, true);
        } finally {
          btnVerifyPub.disabled = false;
          btnVerifyPub.textContent = "✅ 验证后核验归档";
        }
      });
    }

    const btnHumanizeCopy = $("btnHumanizeRunCopy");
    if (btnHumanizeCopy) {
      btnHumanizeCopy.addEventListener("click", async () => {
        btnHumanizeCopy.disabled = true;
        btnHumanizeCopy.textContent = "⏳ 去 AI 味重写中…";
        try {
          const res = await apiPost("/api/runs/humanize-copy", {
            run_id: run.run_id,
            persona: "auto",
            clean_cover_overlay: true,
          });
          if (res.ok) {
            showToast(`✨ 文案真人度提升：${res.before_score} → ${res.after_score}/100（${res.persona_name}）`);
            await loadRuns(run.run_id);
          } else {
            showToast(res.error || "去 AI 味重写失败", true);
          }
        } catch (err) {
          showToast(`去 AI 味重写异常：${err.message}`, true);
        } finally {
          btnHumanizeCopy.disabled = false;
          btnHumanizeCopy.textContent = "✨ 一键去 AI 味重写";
        }
      });
    }

    const btnSmartBgm = $("btnApplySmartBgm");
    if (btnSmartBgm) {
      btnSmartBgm.addEventListener("click", async () => {
        const q = ($("smartBgmQueryInput").value || "").trim();
        if (!q) {
          showToast("请先输入歌曲名或歌手关键词，例如：浪人琵琶 胡66", true);
          return;
        }
        btnSmartBgm.disabled = true;
        btnSmartBgm.textContent = "⏳ 搜曲库并裁高潮…";
        try {
          const res = await apiPost("/api/runs/smart-bgm", {
            run_id: run.run_id,
            query: q,
            bgm_volume: Number($("mixBgmVol").value) / 100,
            original_volume: Number($("mixOrigVol").value) / 100,
          });
          if (res.ok) {
            showToast(`🎵 已智能裁切高潮并混入【${(res.bgm_mix && res.bgm_mix.matched_title) || q}】！`);
            await loadRuns(run.run_id);
          } else {
            showToast(res.error || "智能搜歌混音失败", true);
          }
        } catch (err) {
          showToast(`智能搜歌混音异常：${err.message}`, true);
        } finally {
          btnSmartBgm.disabled = false;
          btnSmartBgm.textContent = "🎵 智能搜歌并裁高潮混入";
        }
      });
    }

    $("btnCopyResumeCmd").addEventListener("click", () => {
      copyToClipboard(buildResumeSlashCommand(run), "已复制 AI 接力直发指令，粘贴给 Antigravity 即可执行");
    });
    $("btnCopyPrivateCmd").addEventListener("click", () => {
      copyToClipboard(buildResumeSlashCommand(run, "private"), "已复制「仅自己可见」私密测试发布指令");
    });
    $("btnExportJyDraft").addEventListener("click", async () => {
      const btn = $("btnExportJyDraft");
      btn.disabled = true;
      btn.textContent = "⏳ 正在直写剪映草稿…";
      try {
        const res = await apiPost("/api/runs/export-jianying-draft", {
          run_id: run.run_id,
          launch_jianying: false,
        });
        if (res.ok && res.draft) {
          showToast(`✅ ${res.draft.elapsed_ms} ms 写入剪映草稿「${res.draft.draft_name}」！打开剪映首页即可精修或 Ctrl+E 导出`);
          await loadRuns(run.run_id);
        } else {
          showToast(res.error || "写入剪映草稿失败", true);
        }
      } catch (err) {
        showToast(`写入剪映草稿异常：${err.message}`, true);
      } finally {
        btn.disabled = false;
        btn.textContent = "✂️ 0.1s 发至剪映草稿箱";
      }
    });

    // 播放器控制
    $("btnTogglePhoneSim").addEventListener("click", () => {
      state.phoneSimMode = !state.phoneSimMode;
      renderSelectedRunDetail();
    });

    const btnSwitchVar = $("btnSwitchVariant");
    if (btnSwitchVar) {
      btnSwitchVar.addEventListener("click", () => {
        state.activeVideoVariant = state.activeVideoVariant === "packaged" ? "source" : "packaged";
        renderSelectedRunDetail();
      });
    }

    $("btnOpenRunFolder").addEventListener("click", () => apiPost("/api/open-explorer", { path: run.run_dir }));
    $("btnCopyFullCopy").addEventListener("click", () => {
      const fullText = `标题：${p.title}\n简介：${p.caption_body} ${tagsFormatted}`.trim();
      copyToClipboard(fullText, "已复制完整标题、简介与话题标签");
    });
    const btnLoc = $("btnLocateVideo");
    if (btnLoc) {
      btnLoc.addEventListener("click", () => apiPost("/api/open-explorer", { path: activeVideoPath }));
    }

    // 封面花字工坊事件
    $("coverStylePills").querySelectorAll("[data-cover-style]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.coverStyleDraft = btn.dataset.coverStyle;
        $("coverStylePills").querySelectorAll("[data-cover-style]").forEach((b) => {
          b.classList.toggle("active", b.dataset.coverStyle === state.coverStyleDraft);
        });
        if (state.coverStyleDraft !== "none" && !$("covTitleInput").value.trim()) {
          $("covTitleInput").value = $("editTitleInput").value.trim() || p.title;
        }
      });
    });

    $("btnUsePlanTitleForCover").addEventListener("click", () => {
      $("covTitleInput").value = $("editTitleInput").value.trim() || p.title;
    });

    const triggerReframeCover = async (overrideTs = null, overrideSource = "") => {
      const btn = $("btnApplyReframeCover");
      btn.disabled = true;
      btn.textContent = "⏳ 正在重绘双封面…";
      try {
        const tsRaw = overrideTs !== null ? overrideTs : $("covTsInput").value;
        const body = {
          run_id: run.run_id,
          timestamp_sec: tsRaw !== "" && tsRaw !== null ? Number(tsRaw) : null,
          cover_source: overrideSource || "",
          overlay_style: state.coverStyleDraft,
          overlay_title: $("covTitleInput").value.trim(),
          overlay_subtitle: $("covSubInput").value.trim(),
        };
        const res = await apiPost("/api/runs/reframe-cover", body);
        if (res.ok) {
          showToast("双封面（4:3 & 3:4）已实时重绘刷新！");
          await loadRuns(run.run_id);
        } else {
          showToast(res.error || "重绘封面失败", true);
        }
      } catch (err) {
        showToast(`重绘封面异常：${err.message}`, true);
      } finally {
        btn.disabled = false;
        btn.textContent = "🎨 立即重绘 4:3 & 3:4 双封面";
      }
    };

    $("btnApplyReframeCover").addEventListener("click", () => triggerReframeCover(null, ""));
    $("btnGrabCurrentFrame").addEventListener("click", () => {
      const videoEl = $("detailVideoPlayer");
      const curSec = videoEl && !Number.isNaN(videoEl.currentTime) ? Number(videoEl.currentTime.toFixed(2)) : 0.5;
      $("covTsInput").value = String(curSec);
      showToast(`已抓取第 ${curSec} 秒画面，正在生成 4:3 & 3:4 双封面…`);
      triggerReframeCover(curSec, "");
    });
    $("btnPickCustomCoverForRun").addEventListener("click", async () => {
      const res = await apiPost("/api/dialog/pick-file", { kind: "image" });
      if (res.ok && !res.cancelled && res.path) {
        await triggerReframeCover(null, res.path);
      }
    });

    // BGM 试听与秒级混音事件
    $("btnPreviewBgmPreset").addEventListener("click", () => {
      const preset = $("mixPresetSelect").value;
      const audioEl = $("bgmPreviewAudio");
      audioEl.classList.remove("hidden");
      audioEl.src = `/api/bgm/preview?preset=${encodeURIComponent(preset)}&v=${Date.now()}`;
      audioEl.play().catch(() => {});
    });

    $("btnPickLocalBgm").addEventListener("click", async () => {
      const res = await apiPost("/api/dialog/pick-file", { kind: "audio" });
      if (res.ok && !res.cancelled && res.path) {
        $("mixLocalAudioInput").value = res.path;
        showToast("已选择本地音频，点击「一键混音」立即生效");
      }
    });

    $("btnApplyMixBgm").addEventListener("click", async () => {
      const btn = $("btnApplyMixBgm");
      btn.disabled = true;
      btn.textContent = "⏳ 正在无损合流并复测响度…";
      try {
        const localAudio = $("mixLocalAudioInput").value.trim();
        const res = await apiPost("/api/runs/mix-bgm", {
          run_id: run.run_id,
          preset_id: localAudio ? "" : $("mixPresetSelect").value,
          bgm_file: localAudio,
          bgm_volume: Number($("mixBgmVol").value) / 100.0,
          original_volume: Number($("mixOrigVol").value) / 100.0,
        });
        if (res.ok) {
          showToast(`混音完成！最新平均响度 ${res.entry.media.mean_volume_db} dB，可立即播放试听`);
          state.activeVideoVariant = "packaged";
          await loadRuns(run.run_id);
        } else {
          showToast(res.error || "混音失败", true);
        }
      } catch (err) {
        showToast(`混音异常：${err.message}`, true);
      } finally {
        btn.disabled = false;
        btn.textContent = "🎵 一键混音并更新上传成片";
      }
    });

    // 封面放大灯箱
    container.querySelectorAll("[data-zoom-src]").forEach((el) => {
      el.addEventListener("click", () => {
        const srcPath = el.dataset.zoomSrc;
        if (!srcPath) return;
        const ver = Number(el.dataset.zoomVer || 0);
        openLightbox(mediaUrl(srcPath, ver || Date.now()), el.dataset.zoomTitle || "高清预览");
      });
    });
  }

  // ==================== 灯箱 ====================
  function openLightbox(url, caption) {
    $("lightboxImg").src = url;
    $("lightboxCaption").textContent = caption;
    $("lightbox").classList.remove("hidden");
  }

  function closeLightbox() {
    $("lightbox").classList.add("hidden");
    $("lightboxImg").src = "";
  }

  // ==================== 全窗口拖拽导入 ====================
  async function uploadDraggedFile(file) {
    showToast(`正在秒速导入：${file.name}…`);
    try {
      const resp = await fetch("/api/upload-local-file", {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "X-File-Name": encodeURIComponent(file.name),
        },
        body: file,
      });
      const res = await resp.json();
      if (!res.ok) {
        showToast(res.error || "导入失败", true);
        return;
      }

      if (res.kind === "video") {
        $("wbVideoPath").value = res.path;
        if (!$("wbTitle").value.trim()) {
          $("wbTitle").value = file.name.replace(/\.[^.]+$/, "").slice(0, 28);
        }
        updateCommandGenerator();
        switchTab("workbench");
        showToast(`已导入视频：${file.name}，正在自动执行音画体检…`);
        await handleInspectLocalVideo();
      } else if (res.kind === "image") {
        $("wbCoverPath").value = res.path;
        updateCommandGenerator();
        showToast(`已导入封面底图：${file.name}`);
      } else if (res.kind === "audio") {
        const mixInput = $("mixLocalAudioInput");
        if (mixInput) {
          mixInput.value = res.path;
          showToast(`已导入本地 BGM：${file.name}，点击「一键混音」即可生效`);
        } else {
          showToast(`已导入本地音频：${res.path}`);
        }
      }
    } catch (err) {
      showToast(`拖拽导入失败：${err.message}`, true);
    }
  }

  function bindGlobalDragAndDrop() {
    let dragCounter = 0;
    const overlay = $("globalDragOverlay");

    window.addEventListener("dragenter", (ev) => {
      ev.preventDefault();
      dragCounter += 1;
      overlay.classList.remove("hidden");
    });
    window.addEventListener("dragover", (ev) => {
      ev.preventDefault();
    });
    window.addEventListener("dragleave", (ev) => {
      ev.preventDefault();
      dragCounter = Math.max(0, dragCounter - 1);
      if (dragCounter === 0) overlay.classList.add("hidden");
    });
    window.addEventListener("drop", async (ev) => {
      ev.preventDefault();
      dragCounter = 0;
      overlay.classList.add("hidden");
      const files = ev.dataTransfer && ev.dataTransfer.files;
      if (files && files.length > 0) {
        await uploadDraggedFile(files[0]);
      }
    });

    const dz = $("wbDropZone");
    if (dz) {
      dz.addEventListener("click", () => $("btnPickVideo").click());
    }
  }

  // ==================== TAB 2: 本地视频体检、打包与 AI 指令台 ====================
  function updateCommandGenerator() {
    const videoPath = $("wbVideoPath").value.trim();
    const coverPath = $("wbCoverPath").value.trim();
    const topic = $("cmdTopic").value.trim();
    const musicMode = $("cmdMusicMode").value;
    const bgmPreset = $("cmdBgmPreset").value;
    const musicQuery = $("cmdMusicQuery").value.trim();
    const account = $("cmdAccount").value.trim() || "MyCreator";
    const visibility = $("cmdVisibility").value;
    const aspect = $("cmdAspect").value;
    const duration = Number($("cmdDuration").value || 20);
    const coverStyle = $("cmdCoverStyle").value;
    const directorStyle = ($("cmdDirectorStyle") && $("cmdDirectorStyle").value) || "auto";
    const bespokeWorld = ($("cmdBespokeWorld") && $("cmdBespokeWorld").value) || "auto";
    const artisanRestraint = $("cmdArtisanRestraint") ? $("cmdArtisanRestraint").checked : true;
    const requireApproval = $("cmdRequireApproval").checked;
    const dryRun = $("cmdDryRun").checked;

    const argsObj = {
      topic,
      video_path: videoPath,
      cover_path: coverPath,
      aspect_ratio: aspect,
      world: bespokeWorld,
      director_style: directorStyle,
      artisan_restraint: artisanRestraint,
      duration_sec: duration,
      music_mode: musicMode,
      bgm_preset: bgmPreset,
      music_query: musicQuery,
      cover_style: coverStyle,
      account_nickname: account,
      visibility,
      require_approval: requireApproval,
      dry_run: dryRun,
    };

    let slashText = "/douyin-autopilot ";
    if (videoPath) {
      slashText += `把 "${videoPath}" `;
      if (musicQuery) slashText += `用剪映配「${musicQuery}」`;
      else if (musicMode === "builtin") slashText += `用内置免版权曲风(${bgmPreset || "cyber_neon"})混音`;
      else if (musicMode === "keep_original") slashText += "保留原声";
      else slashText += "按智能双模处理配乐";
      if (coverStyle !== "none") slashText += `并压印 ${coverStyle} 花字双封面`;
      slashText += requireApproval
        ? `，做好后先停在桌面工作台待我审批（require_approval=true）。`
        : dryRun
          ? `，执行 dry_run 演练预检（不发线上）。`
          : `，完成后直接发布到抖音账号「${account}」（可见性：${visibility}）。`;
    } else {
      slashText += `以「${topic || "账号爆款方向自主选题"}」为主题创作 ${duration} 秒 ${aspect} 作品，配乐模式 ${musicMode}`;
      if (bgmPreset) slashText += `（曲风 ${bgmPreset}）`;
      if (musicQuery) slashText += `（商业曲目 ${musicQuery}）`;
      if (coverStyle !== "none") slashText += `，双封面花字 ${coverStyle}`;
      slashText += requireApproval
        ? `，打包完成后先停在桌面工作台让我检查批准（require_approval=true）。`
        : dryRun
          ? `，仅做 dry_run 演练预检。`
          : `，完成后直接发布到抖音账号「${account}」（可见性：${visibility}）。`;
    }

    $("slashCmdPreview").textContent = slashText;
    $("argsJsonPreview").textContent = JSON.stringify(argsObj, null, 2);
  }

  async function handleInspectLocalVideo() {
    const videoPath = $("wbVideoPath").value.trim();
    if (!videoPath) {
      showToast("请先拖入或浏览选择一个本地视频文件", true);
      return;
    }
    const box = $("wbResultBox");
    box.innerHTML = `<div class="muted-tip">正在运行 ffprobe 与 volumedetect 真实分贝探测…</div>`;
    try {
      const info = await apiPost("/api/inspect-video", {
        video_path: videoPath,
        silence_threshold_db: Number($("wbSilenceDb").value || -45),
        max_size_mib: Number($("wbMaxMib").value || 45),
      });
      if (!info.ok) {
        box.innerHTML = `<div class="pill pill-err">体检失败</div><p style="margin:8px 0 0;color:#fca5a5;">${escapeHtml(info.error)}</p>`;
        return;
      }
      const volPct = dbToMeterPercent(info.mean_volume_db);
      const sizeOk = info.within_size_limit !== undefined ? Boolean(info.within_size_limit) : !info.needs_compression;
      box.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
          <strong>音画体检结果</strong>
          <span class="pill ${info.has_valid_audio ? "pill-ok" : "pill-err"}">
            ${info.has_valid_audio ? "✅ 有效有声视频（可通过静音门禁）" : "⚠️ 无音轨或静音（请选择上方「内置免版权曲风」秒级配乐！）"}
          </span>
        </div>
        <div class="gates-grid">
          <div class="gate-tile ${info.has_valid_audio ? "gate-ok" : "gate-err"}">
            <div class="gate-tile-head"><span>平均响度 / 峰值</span></div>
            <div class="gate-value">${info.mean_volume_db != null ? `${info.mean_volume_db} dB` : "无音轨"}</div>
            <div class="meter-track"><div class="meter-fill ${info.has_valid_audio ? "meter-ok" : "meter-err"}" style="width:${volPct}%"></div></div>
            <div class="gate-sub">峰值：${info.max_volume_db != null ? `${info.max_volume_db} dB` : "—"}</div>
          </div>
          <div class="gate-tile ${sizeOk ? "gate-ok" : "gate-err"}">
            <div class="gate-tile-head"><span>视频体积与画幅</span></div>
            <div class="gate-value">${info.size_mib} MiB · ${info.width}×${info.height}</div>
            <div class="gate-sub">时长 ${info.duration_sec}s · 编码 ${escapeHtml(info.video_codec || "—")} / ${escapeHtml(info.audio_codec || "无音频")}</div>
          </div>
        </div>
      `;
    } catch (err) {
      box.innerHTML = `<div class="pill pill-err">请求失败</div><p>${escapeHtml(err.message)}</p>`;
    }
  }

  async function handlePrepareLocalPackage() {
    const videoPath = $("wbVideoPath").value.trim();
    if (!videoPath) {
      showToast("请先拖入或浏览选择一个本地视频文件", true);
      return;
    }
    const btn = $("btnRunPrepare");
    btn.disabled = true;
    btn.textContent = "⏳ 正在混音/压制并生成双封面…";
    const box = $("wbResultBox");
    box.innerHTML = `<div class="muted-tip">正在执行音画门禁检测、智能压制与 4:3 / 3:4 双封面生成，请稍候…</div>`;

    try {
      const res = await apiPost("/api/prepare-package", {
        video_path: videoPath,
        cover_source: $("wbCoverPath").value.trim(),
        cover_timestamp_sec: $("wbCoverSec").value ? Number($("wbCoverSec").value) : null,
        max_size_mib: Number($("wbMaxMib").value || 45),
        silence_threshold_db: Number($("wbSilenceDb").value || -45),
        title: $("wbTitle").value.trim(),
        caption_body: $("wbCaption").value.trim(),
        hashtags: $("wbTags").value.trim(),
        bgm_preset: $("wbBgmPreset").value,
        overlay_style: $("wbCoverStyle").value,
        overlay_title: $("wbCoverTitle").value.trim() || ($("wbCoverStyle").value !== "none" ? $("wbTitle").value.trim() : ""),
        account_nickname: $("cmdAccount").value.trim() || "MyCreator",
        visibility: $("cmdVisibility").value,
      });
      if (!res.ok) {
        box.innerHTML = `
          <div class="pill pill-err">门禁拦截：${escapeHtml(res.error_code || "REJECTED")}</div>
          <p style="margin:8px 0 0;color:#fca5a5;">${escapeHtml(res.error)}</p>
          <p class="muted-tip" style="margin:6px 0 0;">💡 小贴士：如果是无声视频，可在上方「可选自动配乐」任选一首免版权曲风后再点打包，1 秒即可变有声通过！</p>
        `;
        showToast(res.error || "打包被门禁拦截", true);
        return;
      }

      showToast("预检打包完成！已切换到审片精修台");
      state.filterStatus = "all";
      document.querySelectorAll("#runsFilterBar .filter-chip").forEach((c) => {
        c.classList.toggle("active", c.dataset.filter === "all");
      });
      await loadRuns(res.run_id);
      switchTab("runs");
    } catch (err) {
      box.innerHTML = `<div class="pill pill-err">异常</div><p>${escapeHtml(err.message)}</p>`;
      showToast(`打包异常：${err.message}`, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "📦 生成压制上传包 + 双封面并进入审片台";
    }
  }

  // ==================== TAB 3: 抖音账号与已发作品 ====================
  async function loadDouyinOverview() {
    const banner = $("douyinAuthBanner");
    const notice = $("douyinNotice");
    const grid = $("douyinVideoGrid");
    banner.innerHTML = `<span class="muted-tip">正在通过本机 douyin-open-cli 拉取账号与作品公开数据…</span>`;
    try {
      const data = await apiGet("/api/douyin/overview");
      state.douyinOverview = data;
      renderHeaderBadges();

      banner.innerHTML = `
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <span class="pill ${data.auth.authenticated ? "pill-ok" : "pill-warn"}">
            ${data.auth.authenticated ? "官方开放接口已授权" : "授权待续期"}
          </span>
          <strong>账号：${escapeHtml(data.auth.nickname)}</strong>
          <span class="muted-tip">${escapeHtml(data.auth.status_text)}</span>
        </div>
        <span class="muted-tip">刷新时间：${escapeHtml(data.fetched_at)}</span>
      `;

      if (data.notice) {
        notice.textContent = data.notice;
        notice.classList.remove("hidden");
      } else {
        notice.classList.add("hidden");
      }

      if (!data.videos || !data.videos.length) {
        grid.innerHTML = `<div class="muted-tip">暂未拉取到公开作品列表。</div>`;
        return;
      }

      grid.innerHTML = data.videos
        .map(
          (v) => `
        <article class="dy-video-card">
          ${v.cover_url ? `<img class="dy-cover" src="${escapeHtml(v.cover_url)}" alt="${escapeHtml(v.title)}" />` : `<div class="dy-cover"></div>`}
          <div class="dy-body">
            <div class="dy-title">${escapeHtml(v.title)}</div>
            <div class="dy-desc">${escapeHtml(v.desc || "—")}</div>
            <div class="muted-tip" style="font-size:11px;">发布时间：${escapeHtml(v.create_time || "—")}</div>
            <div class="dy-stats">
              <div><div class="dy-stat-num">${v.digg}</div><div class="dy-stat-lbl">点赞</div></div>
              <div><div class="dy-stat-num">${v.comment}</div><div class="dy-stat-lbl">评论</div></div>
              <div><div class="dy-stat-num">${v.collect}</div><div class="dy-stat-lbl">收藏</div></div>
              <div><div class="dy-stat-num">${v.share}</div><div class="dy-stat-lbl">分享</div></div>
            </div>
          </div>
        </article>`
        )
        .join("");
    } catch (err) {
      banner.innerHTML = `<span class="pill pill-err">拉取失败：${escapeHtml(err.message)}</span>`;
    }
  }

  // ==================== 生成演练样片 & 自测 ====================
  async function handleGenerateDemo() {
    const btn = $("btnGenerateDemo");
    btn.disabled = true;
    btn.textContent = "⏳ 渲染 3 秒有声样片中…";
    try {
      const res = await apiPost("/api/generate-demo", {});
      if (res.ok) {
        showToast("已生成 3 秒 1080p 有声演练样片并裁切好 4:3 / 3:4 双封面！");
        state.filterStatus = "all";
        await loadRuns(res.run_id);
        switchTab("runs");
      } else {
        showToast(res.error || "演练样片生成失败", true);
      }
    } catch (err) {
      showToast(`演练样片生成异常：${err.message}`, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "🎬 生成演练样片";
    }
  }

  async function handleRunSelfTests() {
    const btn = $("btnRunSelfTests");
    const out = $("selfTestOutput");
    btn.disabled = true;
    btn.textContent = "⏳ 正在执行 4 项真实行为测试…";
    out.textContent = "正在隔离临时目录运行 test_pipeline.py，请稍候约 10~20 秒…";
    try {
      const res = await apiPost("/api/run-self-tests", {});
      out.textContent = `[退出码: ${res.exit_code} | 耗时: ${res.elapsed_sec}s]\n\n${res.output || ""}`;
      if (res.ok) {
        showToast(`4 项底层核心门禁行为测试全部通过（${res.elapsed_sec}s）`);
      } else {
        showToast("底层自测未全部通过，请查看日志输出", true);
      }
    } catch (err) {
      out.textContent = `自测调用异常：${err.message}`;
      showToast(`自测异常：${err.message}`, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "▶ 运行 4 项行为自测";
    }
  }

  // ==================== 多窗口会话保活（防后台节流与单窗误杀） ====================
  function startHeartbeat() {
    const clientId = `studio_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
    const payload = JSON.stringify({ client_id: clientId });
    let hasLeft = false;

    const ping = () => {
      fetch("/api/heartbeat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload,
      }).catch(() => {});
    };

    const sendLeave = () => {
      if (hasLeft) return;
      hasLeft = true;
      if (navigator.sendBeacon) {
        const blob = new Blob([payload], { type: "application/json" });
        navigator.sendBeacon("/api/client-leave", blob);
      } else {
        fetch("/api/client-leave", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: payload,
          keepalive: true,
        }).catch(() => {});
      }
    };

    ping();
    setInterval(ping, 5000);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) ping();
    });
    window.addEventListener("focus", ping);
    window.addEventListener("pagehide", sendLeave);
    window.addEventListener("beforeunload", sendLeave);
  }

  // ==================== 初始化 ====================
  function bindEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    document.querySelectorAll("#runsFilterBar .filter-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.filterStatus = chip.dataset.filter;
        document.querySelectorAll("#runsFilterBar .filter-chip").forEach((c) => {
          c.classList.toggle("active", c.dataset.filter === state.filterStatus);
        });
        const visible = getFilteredRuns();
        if (!visible.some((r) => r.run_id === state.selectedRunId)) {
          state.selectedRunId = visible.length > 0 ? visible[0].run_id : null;
        }
        renderRunsSidebar();
        renderSelectedRunDetail();
      });
    });

    $("btnGenerateDemo").addEventListener("click", handleGenerateDemo);
    $("btnEmptyGenerateDemo").addEventListener("click", handleGenerateDemo);
    $("btnReloadRuns").addEventListener("click", () => loadRuns(state.selectedRunId));
    $("btnRefreshAll").addEventListener("click", () => {
      loadSystemCheck();
      loadRuns(state.selectedRunId);
      loadDouyinOverview();
      showToast("已刷新全部状态");
    });
    $("btnOpenRoot").addEventListener("click", () => apiPost("/api/open-explorer", {}));
    $("btnDesktopShortcut").addEventListener("click", async () => {
      const res = await apiPost("/api/create-desktop-shortcut", {});
      if (res.ok) showToast(`已更新桌面快捷方式：${res.shortcut_path}`);
      else showToast(res.error || "创建快捷方式失败", true);
    });

    $("btnPickVideo").addEventListener("click", async () => {
      const res = await apiPost("/api/dialog/pick-file", { kind: "video" });
      if (res.ok && !res.cancelled && res.path) {
        $("wbVideoPath").value = res.path;
        updateCommandGenerator();
        await handleInspectLocalVideo();
      }
    });
    $("btnPickCover").addEventListener("click", async () => {
      const res = await apiPost("/api/dialog/pick-file", { kind: "image" });
      if (res.ok && !res.cancelled && res.path) {
        $("wbCoverPath").value = res.path;
        updateCommandGenerator();
      }
    });
    $("btnRunInspect").addEventListener("click", handleInspectLocalVideo);
    $("btnRunPrepare").addEventListener("click", handlePrepareLocalPackage);

    [
      "wbVideoPath", "wbCoverPath", "cmdTopic", "cmdMusicMode", "cmdBgmPreset",
      "cmdMusicQuery", "cmdAccount", "cmdVisibility", "cmdAspect", "cmdDuration",
      "cmdCoverStyle", "cmdDirectorStyle", "cmdBespokeWorld", "cmdArtisanRestraint", "cmdRequireApproval", "cmdDryRun",
    ].forEach((id) => {
      const el = $(id);
      if (el) {
        el.addEventListener("input", updateCommandGenerator);
        el.addEventListener("change", updateCommandGenerator);
      }
    });

    $("btnCopySlashCmd").addEventListener("click", () => {
      copyToClipboard($("slashCmdPreview").textContent, "已复制 /douyin-autopilot 斜杠指令");
    });
    $("btnCopyArgsJson").addEventListener("click", () => {
      copyToClipboard($("argsJsonPreview").textContent, "已复制 run_workflow Args JSON");
    });

    const btnAuthLogin = $("btnCreatorAuthLogin");
    if (btnAuthLogin) {
      btnAuthLogin.addEventListener("click", async () => {
        btnAuthLogin.disabled = true;
        btnAuthLogin.textContent = "⏳ 等待扫码绑定…";
        showToast("已弹出专属抖音创作者登录窗口，请在窗口中扫码一次完成永久绑定…");
        try {
          const account = ($("cmdAccount")?.value || "").trim() || "MyCreator";
          const res = await apiPost("/api/creator-auth/login", { account, timeout_sec: 180 });
          if (res.ok && res.logged_in) {
            showToast(`✅ ${res.message || "绑定成功！后续发布全程免弹窗"}`);
            btnAuthLogin.textContent = `🔐 已绑定 ${res.nickname || account}`;
          } else {
            showToast(res.error || res.message || "扫码绑定未完成", true);
            btnAuthLogin.textContent = "🔐 绑定免弹窗直发";
          }
        } catch (err) {
          showToast(`创作者登录异常：${err.message}`, true);
          btnAuthLogin.textContent = "🔐 绑定免弹窗直发";
        } finally {
          btnAuthLogin.disabled = false;
        }
      });
    }

    const btnQueue = $("btnRunUnattendedQueue");
    if (btnQueue) {
      btnQueue.addEventListener("click", async () => {
        btnQueue.disabled = true;
        btnQueue.textContent = "⏳ 执行队列中…";
        try {
          const res = await apiPost("/api/queue/run", {
            max_items: 5,
            dry_run: false,
            require_approved: true,
            run_audit: true,
            cleanup_old_private: true,
          });
          showToast(
            `🤖 无人队列完成：共扫描 ${res.selected_count || 0} 条，成功 ${res.published_count || 0} 条，阻断/失败 ${res.failed_count || 0} 条${res.halted_reason ? " · " + res.halted_reason : ""}`,
            !res.ok
          );
          await loadRuns(state.selectedRunId);
        } catch (err) {
          showToast(`无人队列异常：${err.message}`, true);
        } finally {
          btnQueue.disabled = false;
          btnQueue.textContent = "🤖 执行无人队列";
        }
      });
    }

    const btnDoctor = $("btnRunDoctor");
    if (btnDoctor) {
      btnDoctor.addEventListener("click", async () => {
        btnDoctor.disabled = true;
        btnDoctor.textContent = "⏳ 体检中…";
        try {
          const res = await apiGet("/api/doctor?auto_fix=true&check_auth=false");
          if (res.ok) {
            const fixed = (res.auto_fixed || []).join("；");
            showToast(
              `🩺 全栈健康分 ${res.health_score}/100 · 磁盘剩余 ${res.disk_free_gb}GB · 缓存热歌 ${res.bgm_cache_count} 首${fixed ? " · " + fixed : ""}`,
              !res.all_healthy
            );
          } else {
            showToast(res.error || "体检异常", true);
          }
        } catch (err) {
          showToast(`体检失败：${err.message}`, true);
        } finally {
          btnDoctor.disabled = false;
          btnDoctor.textContent = "🩺 体检自愈";
        }
      });
    }

    const btnCreatorWorks = $("btnLoadCreatorWorks");
    if (btnCreatorWorks) {
      const renderCreatorWorks = async () => {
        const box = $("creatorWorksRadarBox");
        btnCreatorWorks.disabled = true;
        btnCreatorWorks.textContent = "⏳ 正在采集创作者后台…";
        try {
          const res = await apiGet("/api/creator/works?limit=12");
          if (!res.ok) {
            box.innerHTML = `<span style="color:#f87171;">采集失败：${escapeHtml(res.reason || res.error || "未知原因")}</span>`;
            return;
          }
          const works = res.works || [];
          box.innerHTML = `
            <div style="width:100%;">
              <div style="margin-bottom:10px;">
                <strong>账号：${escapeHtml(res.account_verified)}</strong> · 总作品 ${escapeHtml(res.total_count ?? works.length)} · 本页私密 ${res.private_count_in_page || 0} / 公开 ${res.public_count_in_page || 0} · 采集耗时 ${res.elapsed_sec}s
              </div>
              <div style="display:grid;gap:8px;">
                ${works
                  .map(
                    (w) => `
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 12px;border-radius:8px;background:rgba(15,23,42,0.65);border:1px solid rgba(148,163,184,0.18);">
                    <div style="min-width:0;flex:1;">
                      <div style="font-weight:600;color:#f1f5f9;">${escapeHtml(w.title)} <span class="pill ${w.is_private ? "pill-warn" : "pill-ok"}">${escapeHtml(w.visibility)}</span></div>
                      <div style="font-size:12px;color:#94a3b8;margin-top:3px;">${escapeHtml(w.publish_time || "")} · 时长 ${escapeHtml(w.duration || "-")} · 播放 ${escapeHtml((w.metrics && w.metrics.play) || "-")} · 点赞 ${escapeHtml((w.metrics && w.metrics.like) || "-")} · 完播率 ${escapeHtml((w.metrics && w.metrics.finish_rate) || "-")}</div>
                    </div>
                    <div style="display:flex;gap:6px;flex-shrink:0;">
                      ${
                        w.is_private
                          ? `<button class="btn btn-secondary btn-work-public" data-title="${escapeHtml(w.title.slice(0, 14))}" data-time="${escapeHtml(w.publish_time || "")}">🌐 转公开</button>
                             <button class="btn btn-warn btn-work-del" data-title="${escapeHtml(w.title.slice(0, 14))}" data-time="${escapeHtml(w.publish_time || "")}">🗑️ 删私密稿</button>`
                          : `<button class="btn btn-ghost btn-work-private" data-title="${escapeHtml(w.title.slice(0, 14))}" data-time="${escapeHtml(w.publish_time || "")}">🔒 转私密</button>`
                      }
                    </div>
                  </div>`
                  )
                  .join("")}
              </div>
            </div>
          `;
          box.querySelectorAll(".btn-work-public, .btn-work-private").forEach((b) => {
            b.addEventListener("click", async () => {
              const vis = b.classList.contains("btn-work-public") ? "public" : "private";
              b.disabled = true;
              const r = await apiPost("/api/creator/work-action", {
                action: "set_visibility",
                title_keyword: b.dataset.title,
                time_hint: b.dataset.time,
                visibility: vis,
              });
              showToast(r.ok ? `✅ 已将权限更新为 ${r.new_visibility}` : r.reason || r.error || "修改失败", !r.ok);
              await renderCreatorWorks();
            });
          });
          box.querySelectorAll(".btn-work-del").forEach((b) => {
            b.addEventListener("click", async () => {
              b.disabled = true;
              const r = await apiPost("/api/creator/work-action", {
                action: "delete",
                title_keyword: b.dataset.title,
                time_hint: b.dataset.time,
                allow_delete_public: false,
              });
              showToast(r.ok ? `🗑️ 已安全清理 ${r.deleted_count || 0} 条私密作品` : r.reason || r.error || "删除拦截", !r.ok);
              await renderCreatorWorks();
            });
          });
        } catch (err) {
          box.innerHTML = `<span style="color:#f87171;">采集异常：${escapeHtml(err.message)}</span>`;
        } finally {
          btnCreatorWorks.disabled = false;
          btnCreatorWorks.textContent = "📡 刷新创作者后台全量作品";
        }
      };
      btnCreatorWorks.addEventListener("click", renderCreatorWorks);
    }

    $("btnRefreshDouyin").addEventListener("click", loadDouyinOverview);
    $("btnRecheckSystem").addEventListener("click", loadSystemCheck);
    $("btnRunSelfTests").addEventListener("click", handleRunSelfTests);

    $("btnCloseLightbox").addEventListener("click", closeLightbox);
    $("lightbox").addEventListener("click", (ev) => {
      if (ev.target === $("lightbox")) closeLightbox();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeLightbox();
    });

    bindGlobalDragAndDrop();
  }

  // ==================== AI 操作实时无感热同步 ====================
  function startLiveSyncWatcher() {
    const checkDigest = async () => {
      try {
        const res = await apiGet("/api/runs/digest");
        if (!res || !res.ok || !res.digest) return;
        if (state.lastRunsDigest === null) {
          state.lastRunsDigest = res.digest;
          return;
        }
        if (res.digest === state.lastRunsDigest) return;

        // 绝不打断正在输入表单或正在播放视频的用户
        const activeTag = (document.activeElement && document.activeElement.tagName) || "";
        const isTyping = activeTag === "INPUT" || activeTag === "TEXTAREA" || activeTag === "SELECT";
        const videoEl = $("detailVideoPlayer");
        const isPlaying = Boolean(videoEl && !videoEl.paused && !videoEl.ended);
        if (isTyping || isPlaying) {
          return;
        }

        const prevCount = state.runs.length;
        state.lastRunsDigest = res.digest;
        const preferId =
          res.count > prevCount && res.latest_run_id ? res.latest_run_id : state.selectedRunId;
        await loadRuns(preferId);
        showToast("⚡ 已自动实时同步 AI 工作台最新修改");
      } catch (_err) {
        // 网络抖动静默忽略
      }
    };
    setInterval(checkDigest, 2500);
  }

  async function init() {
    bindEvents();
    updateCommandGenerator();
    startHeartbeat();
    await loadPresets();
    const qsRun = new URLSearchParams(window.location.search).get("run");
    await Promise.all([loadSystemCheck(), loadRuns(qsRun || null), loadDouyinOverview()]);
    try {
      const initDigest = await apiGet("/api/runs/digest");
      if (initDigest && initDigest.ok) state.lastRunsDigest = initDigest.digest;
    } catch (_e) {}
    startLiveSyncWatcher();
  }

  init();
})();
