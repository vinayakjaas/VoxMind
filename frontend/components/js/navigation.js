/* ═══════════════════════════════════════════════════════
   COMPONENT JS: navigation.js
   Sidebar navigation & view/tab switching
   ══════════════════════════════════════════════════════ */

/**
 * Attaches click listeners to all .nav-btn elements so they call switchView().
 */
function setupNavigation() {
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.addEventListener('click', () => switchView(btn.dataset.view));
    });
}

/**
 * Switches the visible view and updates the active nav button.
 * Also triggers data loading for dashboard / conversations views.
 * @param {string} view
 */
function switchView(view) {
    currentView = view;

    // Update nav buttons
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    const activeBtn = document.querySelector(`[data-view="${view}"]`);
    if (activeBtn) activeBtn.classList.add('active');

    // Update views
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const targetView = document.getElementById(`view-${view}`);
    if (targetView) targetView.classList.add('active');

    // Load data for each view
    if (view === 'dashboard') loadDashboard();
    if (view === 'conversations') loadConversations();
}

/**
 * Switches the active tab inside the conversation detail view.
 * @param {string} tab
 */
function switchTab(tab) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelector(`[data-tab="${tab}"]`).classList.add('active');

    document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
    document.getElementById(`tab-${tab}`).classList.add('active');
}
