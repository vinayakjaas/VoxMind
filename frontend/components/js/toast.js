/* ═══════════════════════════════════════════════════════
   COMPONENT JS: toast.js
   Toast notification system
   ══════════════════════════════════════════════════════ */

/**
 * Displays a toast notification.
 * @param {string} message  - HTML content for the toast.
 * @param {'info'|'success'|'error'|'warning'} type
 */
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('hiding');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}
