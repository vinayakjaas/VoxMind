/* ═══════════════════════════════════════════════════════
   COMPONENT JS: chat.js
   RAG-based conversational Q&A chatbot widget
   ══════════════════════════════════════════════════════ */

let chatOpen = false;
let chatHistory = [];
let chatSending = false;
let chatInitialized = false;

/* ─── Toggle ────────────────────────────────────────── */
function toggleChat() {
    chatOpen = !chatOpen;
    document.getElementById('chat-fab').classList.toggle('open', chatOpen);
    document.getElementById('chat-window').classList.toggle('open', chatOpen);

    if (chatOpen && !chatInitialized) initializeChat();
    if (chatOpen) setTimeout(() => document.getElementById('chat-input').focus(), 350);
}

/* ─── Initialize ────────────────────────────────────── */
async function initializeChat() {
    chatInitialized = true;
    try {
        const res = await fetch(`${API}/chat/greeting`);
        const data = await res.json();
        addChatMessage('assistant', data.greeting);
    } catch {
        addChatMessage('assistant', "👋 Hello! I'm **Chordy**, your conversation assistant. Ask me anything about your transcripts!");
    }
    loadChatStatus();
    loadChatScopeOptions();
}

/* ─── RAG Status ────────────────────────────────────── */
async function loadChatStatus() {
    try {
        const res = await fetch(`${API}/chat/status`);
        const data = await res.json();
        document.getElementById('chat-rag-status').textContent =
            data.total_chunks > 0 ? 'Ready' : 'No data indexed';
        document.getElementById('chat-index-count').textContent =
            `${data.indexed_conversations} conversations • ${data.total_chunks} chunks`;
    } catch {
        document.getElementById('chat-rag-status').textContent = 'Connecting...';
        document.getElementById('chat-index-count').textContent = '—';
    }
}

/* ─── Scope Options ─────────────────────────────────── */
async function loadChatScopeOptions() {
    try {
        const res = await fetch(`${API}/conversations?page=1&page_size=50&status=completed`);
        const data = await res.json();
        const select = document.getElementById('chat-scope-select');
        select.innerHTML = '<option value="">All conversations</option>';
        data.conversations.forEach(conv => {
            const opt = document.createElement('option');
            opt.value = conv.id;
            opt.textContent = conv.title || conv.audio_file_name;
            select.appendChild(opt);
        });
    } catch { /* silently fail */ }
}

/* ─── Send Message ──────────────────────────────────── */
async function sendChatMessage() {
    const input = document.getElementById('chat-input');
    const message = input.value.trim();
    if (!message || chatSending) return;

    chatSending = true;
    document.getElementById('chat-send-btn').disabled = true;

    addChatMessage('user', message);
    chatHistory.push({ role: 'user', content: message });
    input.value = '';
    autoResizeChatInput();
    document.getElementById('chat-quick-actions').style.display = 'none';
    showTypingIndicator();

    try {
        const scopeId = document.getElementById('chat-scope-select').value;
        const res = await fetch(`${API}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message,
                conversation_id: scopeId || null,
                chat_history: chatHistory.slice(-6),
            }),
        });

        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Chat failed (${res.status})`);
        }

        const data = await res.json();
        removeTypingIndicator();
        addChatMessage('assistant', data.answer, data.sources);
        chatHistory.push({ role: 'assistant', content: data.answer });
        loadChatStatus();
    } catch (err) {
        removeTypingIndicator();
        addChatMessage('assistant',
            `⚠️ Sorry, I encountered an error: *${err.message}*\n\nMake sure Ollama is running (\`ollama serve\`) and your conversations are indexed.`
        );
    } finally {
        chatSending = false;
        document.getElementById('chat-send-btn').disabled = false;
        input.focus();
    }
}

/* ─── Add Message ───────────────────────────────────── */
function addChatMessage(role, content, sources = []) {
    const container = document.getElementById('chat-messages');
    const msgDiv = document.createElement('div');
    msgDiv.className = `chat-message ${role}`;

    const avatarDiv = document.createElement('div');
    avatarDiv.className = 'chat-msg-avatar';
    avatarDiv.textContent = role === 'user' ? 'U' : '🎵';

    const bubbleDiv = document.createElement('div');
    bubbleDiv.className = 'chat-msg-bubble';
    bubbleDiv.innerHTML = renderChatMarkdown(content);

    if (sources && sources.length > 0) {
        const sourcesDiv = document.createElement('div');
        sourcesDiv.className = 'chat-sources';
        sourcesDiv.innerHTML = `
            <div class="chat-sources-title">📎 Sources</div>
            ${sources.map(s => `
                <span class="chat-source-chip" onclick="openConversation('${s.conversation_id}')" title="${escapeHtml(s.text_preview)}">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2v10z"/></svg>
                    ${escapeHtml(s.conversation_title || 'Conversation')} (${formatTimestamp(s.start_time)})
                </span>`).join('')}
        `;
        bubbleDiv.appendChild(sourcesDiv);
    }

    msgDiv.appendChild(avatarDiv);
    msgDiv.appendChild(bubbleDiv);
    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
}

/* ─── Typing Indicator ──────────────────────────────── */
function showTypingIndicator() {
    const container = document.getElementById('chat-messages');
    const typing = document.createElement('div');
    typing.className = 'chat-typing';
    typing.id = 'chat-typing-indicator';
    typing.innerHTML = `
        <div class="chat-msg-avatar">🎵</div>
        <div class="typing-dots">
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
            <div class="typing-dot"></div>
        </div>`;
    container.appendChild(typing);
    container.scrollTop = container.scrollHeight;
}

function removeTypingIndicator() {
    const el = document.getElementById('chat-typing-indicator');
    if (el) el.remove();
}

/* ─── Markdown Renderer ─────────────────────────────── */
function renderChatMarkdown(text) {
    if (!text) return '';
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.+?)\*/g, '<em>$1</em>')
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        .replace(/^&gt;\s?(.+)$/gm, '<blockquote>$1</blockquote>')
        .replace(/^[-•]\s+(.+)$/gm, '<li>$1</li>')
        .replace(/^\d+\.\s+(.+)$/gm, '<li>$1</li>')
        .replace(/(<li>.+<\/li>\n?)+/g, '<ul>$&</ul>')
        .replace(/\n/g, '<br>');
}

/* ─── Clear Chat ────────────────────────────────────── */
function clearChat() {
    chatHistory = [];
    document.getElementById('chat-messages').innerHTML = '';
    document.getElementById('chat-quick-actions').style.display = 'flex';
    addChatMessage('assistant', "💬 Chat cleared! Ask me anything about your conversations.");
}

/* ─── Re-index ──────────────────────────────────────── */
async function reindexChat() {
    addChatMessage('assistant', "🔄 Re-indexing all conversations...");
    showTypingIndicator();
    try {
        const res = await fetch(`${API}/chat/index`, { method: 'POST' });
        const data = await res.json();
        removeTypingIndicator();
        addChatMessage('assistant',
            `✅ **Re-indexing complete!**\n\n` +
            `- **${data.indexed_conversations}** conversations indexed\n` +
            `- **${data.total_chunks}** transcript chunks ready\n\n` +
            `You can now ask questions about all your conversations.`
        );
        loadChatStatus();
        loadChatScopeOptions();
    } catch (err) {
        removeTypingIndicator();
        addChatMessage('assistant', `❌ Re-indexing failed: *${err.message}*`);
    }
}

/* ─── Quick Question ────────────────────────────────── */
function askQuickQuestion(question) {
    document.getElementById('chat-input').value = question;
    sendChatMessage();
}

/* ─── Keyboard Handling ─────────────────────────────── */
function handleChatKeydown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendChatMessage();
    }
}

/* ─── Auto-resize Textarea ──────────────────────────── */
function autoResizeChatInput() {
    const input = document.getElementById('chat-input');
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 100) + 'px';
}

document.addEventListener('DOMContentLoaded', () => {
    const chatInput = document.getElementById('chat-input');
    if (chatInput) chatInput.addEventListener('input', autoResizeChatInput);
});
