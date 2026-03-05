/* ═══════════════════════════════════════════════════════
   Chordy — Application Entry Point
   ══════════════════════════════════════════════════════
   All feature logic is split into component files under:
     components/js/utils.js          — shared utilities
     components/js/toast.js          — toast notifications
     components/js/navigation.js     — view/tab switching
     components/js/dashboard.js      — health check + stats
     components/js/conversations.js  — list, search, polling
     components/js/detail.js         — conversation detail tabs
     components/js/upload.js         — drag-drop file upload
     components/js/chat.js           — RAG chatbot widget
   ══════════════════════════════════════════════════════ */

const API = 'http://localhost:8000/api';
let currentView = 'dashboard';
let selectedFile = null;
let pollingTimers = {};

/* ─── Init ──────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
    setupNavigation();
    setupUploadDragDrop();
    checkHealth();
    loadDashboard();

    // Periodically refresh health
    setInterval(checkHealth, 30000);
});
