/* ═══════════════════════════════════════════════════════
   COMPONENT JS: conversations.js
   Conversation list loading, rendering, search/filter
   and polling for in-progress conversations
   ══════════════════════════════════════════════════════ */

/* ─── Load & Render ─────────────────────────────────── */
/**
 * Fetches the conversation list with optional search/status filter and renders it.
 * @param {string} search
 * @param {string} status
 */
async function loadConversations(search = '', status = '') {
    const container = document.getElementById('conversations-list');
    container.innerHTML = '<div class="loading-center"><div class="spinner"></div><span>Loading conversations...</span></div>';

    try {
        let url = `${API}/conversations?page=1&page_size=50`;
        if (search) url += `&search=${encodeURIComponent(search)}`;
        if (status) url += `&status=${encodeURIComponent(status)}`;

        const res = await fetch(url);
        const data = await res.json();
        renderConversationList(data.conversations, 'conversations-list', false);
    } catch (err) {
        container.innerHTML = `<div class="empty-state"><p>Failed to load conversations</p><span>${err.message}</span></div>`;
    }
}

/**
 * Renders an array of conversation objects into a container.
 * @param {Array}   conversations
 * @param {string}  containerId
 * @param {boolean} showEmpty  - Show empty state when array is empty.
 */
function renderConversationList(conversations, containerId, showEmpty = true) {
    const container = document.getElementById(containerId);

    if (!conversations || conversations.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" width="48" height="48">
                    <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2v10z"/>
                </svg>
                <p>No conversations yet</p>
                <span>Upload an audio file to get started</span>
            </div>`;
        return;
    }

    container.innerHTML = conversations.map(conv => `
        <div class="conversation-card" onclick="openConversation('${conv.id}')">
            <div class="conv-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                    <path d="M12 2a3 3 0 00-3 3v7a3 3 0 006 0V5a3 3 0 00-3-3z"/>
                    <path d="M19 10v2a7 7 0 01-14 0v-2"/>
                </svg>
            </div>
            <div class="conv-info">
                <div class="conv-title">${escapeHtml(conv.title || conv.audio_file_name)}</div>
                <div class="conv-meta">
                    <span>${formatDuration(conv.duration)}</span>
                    <span>•</span>
                    <span>${formatDate(conv.created_at)}</span>
                </div>
            </div>
            <span class="status-badge ${conv.status}">${conv.status}</span>
            <div class="conv-arrow">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="9 18 15 12 9 6"/>
                </svg>
            </div>
        </div>
    `).join('');

    // Start polling for any in-progress conversations
    conversations.forEach(conv => {
        if (['uploaded', 'transcribing', 'analyzing'].includes(conv.status)) {
            startPolling(conv.id);
        }
    });
}

/* ─── Search & Filter ───────────────────────────────── */
function handleSearch() {
    const search = document.getElementById('search-input').value;
    const status = document.getElementById('status-filter').value;
    loadConversations(search, status);
}

function handleFilter() {
    handleSearch();
}

/* ─── Polling for In-Progress ───────────────────────── */
/**
 * Sets up a 5-second polling interval for a single conversation.
 * Stops automatically when status reaches completed or failed.
 * @param {string} conversationId
 */
function startPolling(conversationId) {
    if (pollingTimers[conversationId]) return;

    pollingTimers[conversationId] = setInterval(async () => {
        try {
            const res = await fetch(`${API}/conversations/${conversationId}`);
            const data = await res.json();

            if (['completed', 'failed'].includes(data.status)) {
                clearInterval(pollingTimers[conversationId]);
                delete pollingTimers[conversationId];

                if (data.status === 'completed') {
                    showToast('Conversation processed successfully!', 'success');
                } else {
                    showToast(`Processing failed: ${data.error_message || 'Unknown error'}`, 'error');
                }

                if (currentView === 'dashboard') loadDashboard();
                if (currentView === 'conversations') loadConversations();
            }
        } catch { /* ignore poll errors */ }
    }, 5000);
}
