const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const fileList = document.getElementById('file-list');
const documentList = document.getElementById('document-list');
const noDocuments = document.getElementById('no-documents');

function csrfToken() {
    return document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
}

function createDocumentItem(syllabus, statusText = '') {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'syllabus-file-button';
    button.textContent = syllabus.name;
    button.addEventListener('click', () => showPreview(syllabus));

    item.appendChild(button);
    if (statusText) {
        const status = document.createElement('span');
        status.className = 'syllabus-file-status';
        status.textContent = statusText;
        item.appendChild(status);
    }
    return item;
}

async function showPreview(document) {
    preview.hidden = false;
    previewTitle.textContent = document.name;
    previewStatus.textContent = 'Loading syllabus...';
    previewText.textContent = '';

    try {
        const response = await fetch(document.preview_url);
        const result = await response.json();
        if (!response.ok) {
            throw new Error(result.error || 'Could not load this syllabus.');
        }
        previewStatus.textContent = result.text
            ? 'Extracted syllabus text'
            : 'No readable text could be extracted from this file.';
        previewText.textContent = result.text;
    } catch (error) {
        previewStatus.textContent = error.message || 'Could not load this syllabus.';
    }
}

async function loadDocuments() {
    try {
        const response = await fetch('/api/documents/');
        if (!response.ok) {
            throw new Error('Could not load your uploaded syllabi.');
        }
        const documents = await response.json();
        documents.forEach(document => fileList.appendChild(createDocumentItem(document)));
    } catch (error) {
        const item = document.createElement('li');
        item.textContent = error.message || 'Could not load your uploaded syllabi.';
        fileList.appendChild(item);
    }
}

dropzone.addEventListener('click', () => fileInput.click());
dropzone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        fileInput.click();
    }
});

['dragenter', 'dragover'].forEach(type => {
    dropzone.addEventListener(type, (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    })
});

['dragleave', 'drop'].forEach(type => {
    dropzone.addEventListener(type, (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });
});

dropzone.addEventListener('drop', (e) => handleFiles(e.dataTransfer.files));
fileInput.addEventListener('change', () => handleFiles(fileInput.files));
document.getElementById('close-preview').addEventListener('click', () => {
    preview.hidden = true;
});

window.addEventListener('dragover', (e) => e.preventDefault());
window.addEventListener('drop', (e) => e.preventDefault());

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
            if (!response.ok) {
                throw new Error(result.error || 'Upload failed.');
            }
            const document = {
                id: result.document_id,
                name: result.name,
                preview_url: result.preview_url
            };
            const status = `Uploaded; read ${result.characters_read} characters; imported ${result.assignments.length} assignments`;
            pendingItem.replaceWith(createDocumentItem(document, status));
        } catch (error) {
            pendingItem.textContent += ` — upload failed: ${error.message || 'Unknown error'}`;
        }
    }
    loadDocuments();
}

async function loadDocuments() {
    const response = await fetch('/api/documents/');
    if (!response.ok) throw new Error('Could not load uploaded syllabi');
    const documents = await response.json();
    documentList.innerHTML = '';
    noDocuments.hidden = documents.length > 0;
    for (const document of documents) {
        const li = document.createElement('li');
        const label = document.createElement('span');
        label.textContent = `${document.name} (${new Date(document.uploaded_at).toLocaleDateString()}) `;
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn';
        button.textContent = 'Reread file';
        button.addEventListener('click', async () => {
            button.disabled = true;
            button.textContent = 'Rereading…';
            try {
                const reread = await fetch(`/api/documents/${document.id}/reread/`, {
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

loadDocuments().catch(console.error);

