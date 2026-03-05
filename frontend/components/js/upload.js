/* ═══════════════════════════════════════════════════════
   COMPONENT JS: upload.js
   File selection, drag-drop, form submission, progress
   ══════════════════════════════════════════════════════ */

/* ─── Setup Drag & Drop ─────────────────────────────── */
/**
 * Wires up the upload dropzone for click-to-browse and drag-and-drop.
 */
function setupUploadDragDrop() {
    const dropzone = document.getElementById('upload-dropzone');
    const fileInput = document.getElementById('file-input');

    dropzone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', (e) => {
        if (e.target.files[0]) selectFile(e.target.files[0]);
    });

    ['dragenter', 'dragover'].forEach(event => {
        dropzone.addEventListener(event, (e) => {
            e.preventDefault();
            dropzone.classList.add('drag-over');
        });
    });

    ['dragleave', 'drop'].forEach(event => {
        dropzone.addEventListener(event, (e) => {
            e.preventDefault();
            dropzone.classList.remove('drag-over');
        });
    });

    dropzone.addEventListener('drop', (e) => {
        const file = e.dataTransfer.files[0];
        if (file) selectFile(file);
    });
}

/* ─── File Selection ────────────────────────────────── */
/**
 * Stores the selected file and shows the upload form.
 * @param {File} file
 */
function selectFile(file) {
    selectedFile = file;
    document.getElementById('selected-file-name').textContent = file.name;
    document.getElementById('selected-file-size').textContent = formatFileSize(file.size);
    document.getElementById('upload-dropzone').style.display = 'none';
    document.getElementById('upload-form').style.display = 'flex';
}

/**
 * Resets the upload form back to the dropzone state.
 */
function clearFileSelection() {
    selectedFile = null;
    document.getElementById('file-input').value = '';
    document.getElementById('upload-dropzone').style.display = '';
    document.getElementById('upload-form').style.display = 'none';
    document.getElementById('upload-progress').style.display = 'none';
    document.getElementById('upload-submit').disabled = false;
}

/* ─── Submit Upload ─────────────────────────────────── */
/**
 * Sends the selected file and form metadata to the API,
 * shows upload progress, then redirects to the conversations view.
 */
async function submitUpload() {
    if (!selectedFile) return;

    const submitBtn = document.getElementById('upload-submit');
    const progress = document.getElementById('upload-progress');
    const progressFill = document.getElementById('progress-fill');
    const progressText = document.getElementById('progress-text');

    submitBtn.disabled = true;
    progress.style.display = 'block';
    progressFill.style.width = '10%';
    progressText.textContent = 'Uploading file...';

    const formData = new FormData();
    formData.append('audio', selectedFile);

    const title = document.getElementById('upload-title').value;
    if (title) formData.append('title', title);

    const language = document.getElementById('upload-language').value;
    if (language) formData.append('language', language);

    const skipAnalysis = document.getElementById('upload-skip-analysis').checked;
    formData.append('skip_analysis', skipAnalysis);
    formData.append('skip_speaker_id', true);

    try {
        progressFill.style.width = '30%';
        progressText.textContent = 'Sending to server...';

        const res = await fetch(`${API}/conversations/upload`, {
            method: 'POST',
            body: formData,
        });

        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.detail || `Upload failed (${res.status})`);
        }

        const data = await res.json();

        progressFill.style.width = '100%';
        progressText.textContent = '✅ Uploaded! Processing in background...';

        showToast('Audio uploaded! Processing will continue in the background.', 'success');
        startPolling(data.id);

        setTimeout(() => {
            clearFileSelection();
            switchView('conversations');
            loadConversations();
        }, 2000);

    } catch (err) {
        progressFill.style.width = '0%';
        progressText.textContent = `❌ ${err.message}`;
        submitBtn.disabled = false;
        showToast(err.message, 'error');
    }
}
