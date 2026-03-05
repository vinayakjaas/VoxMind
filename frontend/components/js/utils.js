/* ═══════════════════════════════════════════════════════
   COMPONENT JS: utils.js
   Shared utility functions — HTML escaping, date &
   duration formatting, file size, language lookup
   ══════════════════════════════════════════════════════ */

/**
 * Safely escapes user-supplied strings for innerHTML rendering.
 * @param {string} str
 * @returns {string}
 */
function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

/**
 * Formats a duration in seconds to a human-readable string, e.g. "3m 42s".
 * @param {number} seconds
 * @returns {string}
 */
function formatDuration(seconds) {
    if (!seconds || seconds === 0) return '—';
    const m = Math.floor(seconds / 60);
    const s = Math.round(seconds % 60);
    if (m === 0) return `${s}s`;
    return `${m}m ${s}s`;
}

/**
 * Formats a segment timestamp (seconds) to M:SS.d format.
 * @param {number} seconds
 * @returns {string}
 */
function formatTimestamp(seconds) {
    if (seconds == null) return '—';
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    const ms = Math.round((seconds % 1) * 10);
    return `${m}:${String(s).padStart(2, '0')}.${ms}`;
}

/**
 * Formats an ISO date string to a relative label ("3m ago", "Yesterday", etc.).
 * @param {string} dateStr
 * @returns {string}
 */
function formatDate(dateStr) {
    if (!dateStr) return '—';
    const d = new Date(dateStr);
    const now = new Date();
    const diffMs = now - d;
    const diffH = diffMs / (1000 * 60 * 60);

    if (diffH < 1) return `${Math.round(diffMs / 60000)}m ago`;
    if (diffH < 24) return `${Math.round(diffH)}h ago`;
    if (diffH < 48) return 'Yesterday';

    return d.toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: d.getFullYear() !== now.getFullYear() ? 'numeric' : undefined,
    });
}

/**
 * Formats a file size in bytes to a human-readable string.
 * @param {number} bytes
 * @returns {string}
 */
function formatFileSize(bytes) {
    if (!bytes) return '—';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Returns a human-readable language name from a BCP-47 code.
 * @param {string} code
 * @returns {string}
 */
function getLanguageName(code) {
    const langs = {
        en: 'English', hi: 'Hindi', es: 'Spanish', fr: 'French',
        de: 'German', ja: 'Japanese', zh: 'Chinese', ko: 'Korean',
        pt: 'Portuguese', ru: 'Russian', ar: 'Arabic', it: 'Italian',
    };
    return langs[code] || code || 'Auto';
}
