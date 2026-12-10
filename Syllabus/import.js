const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const fileList = document.getElementById('file-list');
const documentList = document.getElementById('document-list');
const preview = document.getElementById('syllabus-preview');
const previewTitle = document.getElementById('preview-title');
const previewStatus = document.getElementById('preview-status');
const previewText = document.getElementById('preview-text');
const noDocuments = document.getElementById('no-documents');

function csrfToken() {
    return document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
}

async function showPreview(syllabus) {
    if (!preview) return;
    preview.hidden = false;
    previewTitle.textContent = syllabus.name;
    previewStatus.textContent = 'Loading syllabus...';
    previewText.textContent = '';
    try {
        const response = await fetch(syllabus.preview_url);
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'Could not load this syllabus.');
        previewStatus.textContent = result.text ? 'Extracted syllabus text' : 'No readable text was extracted.';
        previewText.textContent = result.text;
    } catch (error) {
        previewStatus.textContent = error.message || 'Could not load this syllabus.';
    }
}

function createDocumentItem(syllabus, statusText = '') {
    const item = document.createElement('li');
    const previewButton = document.createElement('button');
    previewButton.type = 'button';
    previewButton.className = 'syllabus-file-button';
    previewButton.textContent = syllabus.name;
    previewButton.addEventListener('click', () => showPreview(syllabus));
    item.appendChild(previewButton);

    const rereadButton = document.createElement('button');
    rereadButton.type = 'button';
    rereadButton.className = 'btn';
    rereadButton.textContent = 'Reread file';
    rereadButton.addEventListener('click', async () => {
        rereadButton.disabled = true;
        try {
            const response = await fetch(`/api/documents/${syllabus.id}/reread/`, {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken() }
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Reread failed.');
            rereadButton.textContent = `Reread: ${result.assignments.length} assignments`;
        } catch (error) {
            rereadButton.textContent = error.message || 'Reread failed.';
        } finally {
            rereadButton.disabled = false;
        }
    });
    item.appendChild(rereadButton);

    if (statusText) {
        const status = document.createElement('span');
        status.className = 'syllabus-file-status';
        status.textContent = statusText;
        item.appendChild(status);
    }
    return item;
}

async function loadDocuments() {
    const response = await fetch('/api/documents/');
    if (!response.ok) throw new Error('Could not load uploaded syllabi.');
    const documents = await response.json();
    const list = documentList || fileList;
    list.innerHTML = '';
    documents.forEach(syllabus => list.appendChild(createDocumentItem(syllabus)));
}

async function handleFiles(files) {
    for (const file of files) {
        const pendingItem = document.createElement('li');
        pendingItem.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB) - uploading`;
        fileList.appendChild(pendingItem);
        const formData = new FormData();
        formData.append('file', file);
        try {
            const response = await fetch('/api/syllabi/', {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken() },
                body: formData
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Upload failed.');
            pendingItem.replaceWith(createDocumentItem({
                id: result.document_id,
                name: result.name,
                preview_url: result.preview_url
            }, `Uploaded; read ${result.characters_read} characters; imported ${result.assignments.length} assignments`));
            await loadDocuments();
        } catch (error) {
            pendingItem.textContent += ` — upload failed: ${error.message || 'Unknown error'}`;
        }
    }
}

dropzone.addEventListener('click', () => fileInput.click());
dropzone.addEventListener('keydown', event => {
    if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        fileInput.click();
    }
});
async function loadDocuments() {
    const response = await fetch('/api/documents/');
    if (!response.ok) throw new Error('Could not load uploaded syllabi');
    const documents = await response.json();
    documentList.innerHTML = '';
    noDocuments.hidden = documents.length > 0;
    for (const syllabus of documents) {
        const li = document.createElement('li');
        const label = document.createElement('span');
        label.textContent = `${syllabus.name} (${new Date(syllabus.uploaded_at).toLocaleDateString()}) `;
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn';
        button.textContent = 'Reread file';
        button.addEventListener('click', async () => {
            button.disabled = true;
            button.textContent = 'Rereading…';
            try {
                const reread = await fetch(`/api/documents/${syllabus.id}/reread/`, {
                    method: 'POST',
                    headers: { 'X-CSRFToken': csrfToken() }
                });
                const result = await reread.json();
                if (!reread.ok) throw new Error(result.error || 'Reread failed');
                button.textContent = `Reread: ${result.assignments.length} assignments`;
            } catch (error) {
                button.textContent = 'Reread failed';
                console.error(error);
            } finally {
                button.disabled = false;
            }
        });
        li.append(label, button);
        documentList.appendChild(li);
    }
}
dropzone.addEventListener('drop', event => {
    event.preventDefault();
    dropzone.classList.remove('dragover');
    handleFiles(event.dataTransfer.files);
});
fileInput.addEventListener('change', () => handleFiles(fileInput.files));
['dragenter', 'dragover'].forEach(type => dropzone.addEventListener(type, event => {
    event.preventDefault();
    dropzone.classList.add('dragover');
}));
dropzone.addEventListener('dragleave', event => {
    event.preventDefault();
    dropzone.classList.remove('dragover');
});
const closePreview = document.getElementById('close-preview');
if (closePreview) closePreview.addEventListener('click', () => { preview.hidden = true; });

loadDocuments().catch(console.error);

