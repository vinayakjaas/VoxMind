/* ═══════════════════════════════════════════════════════
   COMPONENT JS: dashboard.js
   Health check, dashboard stats & recent conversation list
   ══════════════════════════════════════════════════════ */

/* ─── Health Check ──────────────────────────────────── */
/**
 * Polls the /health endpoint and updates the sidebar indicator.
 */
async function checkHealth() {
    try {
        const res = await fetch(`${API.replace('/api', '')}/health`);
        const data = await res.json();
        const dot = document.querySelector('.health-dot');
        const text = document.querySelector('.health-text');
        if (data.status === 'healthy') {
            dot.className = 'health-dot healthy';
            text.textContent = 'All systems go';
        } else {
            dot.className = 'health-dot degraded';
            text.textContent = 'Degraded';
        }
    } catch {
        const dot = document.querySelector('.health-dot');
        const text = document.querySelector('.health-text');
        dot.className = 'health-dot';
        text.textContent = 'Offline';
    }
}

/* ─── Dashboard ─────────────────────────────────────── */
/**
 * Loads stat counters and the 5 most recent conversations.
 */
async function loadDashboard() {
    // Stats
    try {
        const res = await fetch(`${API}/stats`);
        const stats = await res.json();
        animateValue('stat-total', stats.total_conversations || 0);
        animateValue('stat-completed', stats.completed_conversations || 0);
        animateValue('stat-processing', stats.processing_conversations || 0);
        animateValue('stat-speakers', stats.known_speakers_in_faiss || 0);
    } catch { /* silently fail */ }

    // Recent conversations
    try {
        const res = await fetch(`${API}/conversations?page=1&page_size=5`);
        const data = await res.json();
        renderConversationList(data.conversations, 'recent-list', true);
    } catch { /* silently fail */ }
}

/**
 * Animates a numeric counter from its current value to `target`.
 * @param {string} elementId
 * @param {number} target
 */
function animateValue(elementId, target) {
    const el = document.getElementById(elementId);
    if (!el) return;

    const duration = 600;
    const start = parseInt(el.textContent) || 0;
    if (start === target) { el.textContent = target; return; }

    const startTime = performance.now();
    function update(now) {
        const progress = Math.min((now - startTime) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = Math.round(start + (target - start) * eased);
        if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
}
