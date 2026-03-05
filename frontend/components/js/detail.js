/* ═══════════════════════════════════════════════════════
   COMPONENT JS: detail.js
   Conversation detail view — opening, rendering all tabs
   ══════════════════════════════════════════════════════ */

/* ─── Open Conversation ─────────────────────────────── */
/**
 * Navigates to the detail view and loads a single conversation by ID.
 * @param {string} id
 */
async function openConversation(id) {
    switchView('detail');

    document.getElementById('detail-title').textContent = 'Loading...';
    document.getElementById('detail-subtitle').textContent = '';
    document.querySelectorAll('.tab-pane').forEach(p =>
        p.innerHTML = '<div class="loading-center"><div class="spinner"></div></div>'
    );

    try {
        const res = await fetch(`${API}/conversations/${id}`);
        const conv = await res.json();
        renderConversationDetail(conv);
    } catch (err) {
        showToast('Failed to load conversation', 'error');
    }
}

/* ─── Render Detail ─────────────────────────────────── */
/**
 * Populates all detail view sections from a conversation object.
 * @param {Object} conv
 */
function renderConversationDetail(conv) {
    document.getElementById('detail-title').textContent = conv.title || conv.audio_file_name;
    document.getElementById('detail-subtitle').textContent = conv.audio_file_name;
    document.getElementById('detail-status-badge').innerHTML =
        `<span class="status-badge ${conv.status}">${conv.status}</span>`;

    document.getElementById('detail-duration').textContent = formatDuration(conv.duration);
    document.getElementById('detail-language').textContent = getLanguageName(conv.language);
    document.getElementById('detail-date').textContent = formatDate(conv.created_at);

    renderTranscript(conv.segments || []);
    renderSummary(conv.analysis);
    renderTopics(conv.analysis);
    renderEmotions(conv.analysis);
    renderIntents(conv.analysis);
    renderPainPoints(conv.analysis);
    renderActionItems(conv.analysis);
    renderSpeakerStats(conv.analysis);

    switchTab('transcript');
}

/* ─── Tab Renderers ─────────────────────────────────── */

function renderTranscript(segments) {
    const pane = document.getElementById('tab-transcript');
    if (!segments.length) {
        pane.innerHTML = '<div class="empty-state"><p>No transcript segments</p><span>This conversation has not been transcribed yet.</span></div>';
        return;
    }
    pane.innerHTML = segments.map(seg => `
        <div class="transcript-segment">
            <div class="seg-time">${formatTimestamp(seg.start_time)} → ${formatTimestamp(seg.end_time)}</div>
            <div class="seg-text">${escapeHtml(seg.text)}</div>
        </div>`
    ).join('');
}

function renderSummary(analysis) {
    const pane = document.getElementById('tab-summary');
    if (!analysis || !analysis.summary) {
        pane.innerHTML = '<div class="empty-state"><p>No summary available</p><span>Analysis may still be processing or was skipped.</span></div>';
        return;
    }
    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Conversation Summary</div>
            <div class="summary-text">${escapeHtml(analysis.summary)}</div>
        </div>
        ${analysis.model_used ? `<div class="meta-chip" style="margin-top:12px;display:inline-flex;"><span>Model: ${escapeHtml(analysis.model_used)}</span></div>` : ''}
        ${analysis.processing_time_sec ? `<div class="meta-chip" style="margin-top:12px;margin-left:6px;display:inline-flex;"><span>Processing: ${analysis.processing_time_sec.toFixed(1)}s</span></div>` : ''}
    `;
}

function renderTopics(analysis) {
    const pane = document.getElementById('tab-topics');
    if (!analysis || !analysis.topics || !analysis.topics.length) {
        pane.innerHTML = '<div class="empty-state"><p>No topics detected</p></div>';
        return;
    }
    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Detected Topics</div>
            <div class="topic-tags">
                ${analysis.topics.map(t => {
        const text = typeof t === 'string' ? t : (t.topic || t.name || JSON.stringify(t));
        return `<span class="topic-tag">${escapeHtml(text)}</span>`;
    }).join('')}
            </div>
        </div>
    `;
}

function renderEmotions(analysis) {
    const pane = document.getElementById('tab-emotions');
    if (!analysis || !analysis.emotions || !analysis.emotions.length) {
        pane.innerHTML = '<div class="empty-state"><p>No emotions detected</p></div>';
        return;
    }
    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Emotions &amp; Sentiment</div>
            ${analysis.emotions.map(e => `
                <div class="analysis-item">
                    <span class="badge badge-emotion">${escapeHtml(e.emotion || 'unknown')}</span>
                    <div class="analysis-item-content">
                        <div class="analysis-item-label" style="color:var(--accent-rose);">
                            ${escapeHtml(e.emotion || '—')} — ${escapeHtml(e.sentiment || '—')}
                        </div>
                        ${e.confidence ? `<div class="analysis-item-speaker">Confidence: ${(e.confidence * 100).toFixed(0)}%</div>` : ''}
                    </div>
                </div>`).join('')}
        </div>
    `;
}

function renderIntents(analysis) {
    const pane = document.getElementById('tab-intents');
    if (!analysis || !analysis.intents || !analysis.intents.length) {
        pane.innerHTML = '<div class="empty-state"><p>No intents detected</p></div>';
        return;
    }
    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Detected Intents</div>
            ${analysis.intents.map(i => `
                <div class="analysis-item">
                    <span class="badge badge-intent">${escapeHtml(i.intent || 'unknown')}</span>
                    <div class="analysis-item-content">
                        <div class="analysis-item-text">${escapeHtml(i.text || '—')}</div>
                        ${i.confidence ? `<div class="analysis-item-speaker">Confidence: ${(i.confidence * 100).toFixed(0)}%</div>` : ''}
                    </div>
                </div>`).join('')}
        </div>
    `;
}

function renderPainPoints(analysis) {
    const pane = document.getElementById('tab-pain-points');
    if (!analysis || !analysis.pain_points || !analysis.pain_points.length) {
        pane.innerHTML = '<div class="empty-state"><p>No pain points detected</p></div>';
        return;
    }
    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Pain Points &amp; Frustrations</div>
            ${analysis.pain_points.map(p => `
                <div class="analysis-item severity-${(p.severity || 'medium').toLowerCase()}">
                    <span class="badge badge-severity">${escapeHtml(p.severity || 'medium')}</span>
                    <div class="analysis-item-content">
                        <div class="analysis-item-text">${escapeHtml(p.issue || '—')}</div>
                        ${p.context ? `<div class="analysis-item-speaker">Context: ${escapeHtml(p.context)}</div>` : ''}
                    </div>
                </div>`).join('')}
        </div>
    `;
}

function renderActionItems(analysis) {
    const pane = document.getElementById('tab-actions');
    if (!analysis || !analysis.action_items || !analysis.action_items.length) {
        pane.innerHTML = '<div class="empty-state"><p>No action items detected</p></div>';
        return;
    }
    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Action Items</div>
            ${analysis.action_items.map(a => `
                <div class="analysis-item priority-${(a.priority || 'medium').toLowerCase()}">
                    <span class="badge badge-priority">${escapeHtml(a.priority || 'medium')}</span>
                    <div class="analysis-item-content">
                        <div class="analysis-item-text">${escapeHtml(a.task || '—')}</div>
                        ${a.assignee ? `<div class="analysis-item-speaker">Assignee: ${escapeHtml(a.assignee)}</div>` : ''}
                        ${a.deadline ? `<div class="analysis-item-speaker">Deadline: ${escapeHtml(a.deadline)}</div>` : ''}
                    </div>
                </div>`).join('')}
        </div>
    `;
}

function renderSpeakerStats(analysis) {
    const pane = document.getElementById('tab-stats');
    if (!analysis || !analysis.speaker_stats || !analysis.speaker_stats.length) {
        pane.innerHTML = '<div class="empty-state"><p>No statistics available</p></div>';
        return;
    }

    const total = analysis.speaker_stats.reduce((acc, s) => ({
        speaking_time: acc.speaking_time + (s.total_speaking_time || 0),
        word_count: acc.word_count + (s.word_count || 0),
        segment_count: acc.segment_count + (s.segment_count || 0),
    }), { speaking_time: 0, word_count: 0, segment_count: 0 });

    pane.innerHTML = `
        <div class="analysis-card">
            <div class="analysis-card-title">Conversation Statistics</div>
            <div class="stats-summary-grid">
                <div class="stats-summary-item">
                    <span class="stats-summary-value">${formatDuration(total.speaking_time)}</span>
                    <span class="stats-summary-label">Total Speaking Time</span>
                </div>
                <div class="stats-summary-item">
                    <span class="stats-summary-value">${total.word_count.toLocaleString()}</span>
                    <span class="stats-summary-label">Total Words</span>
                </div>
                <div class="stats-summary-item">
                    <span class="stats-summary-value">${total.segment_count}</span>
                    <span class="stats-summary-label">Segments</span>
                </div>
                <div class="stats-summary-item">
                    <span class="stats-summary-value">${analysis.speaker_stats.length}</span>
                    <span class="stats-summary-label">Participants</span>
                </div>
            </div>
        </div>
    `;
}
