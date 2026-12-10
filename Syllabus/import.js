const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const fileList = document.getElementById('file-list');
const documentList = document.getElementById('document-list');
const noDocuments = document.getElementById('no-documents');

function csrfToken() {
    return document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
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

window.addEventListener('dragover', (e) => e.preventDefault());
window.addEventListener('drop', (e) => e.preventDefault());

async function handleFiles(files) {
    for (const file of files) {
        const li = document.createElement('li');
        li.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
        fileList.appendChild(li);
        const formData = new FormData();
        formData.append('file', file);
        const response = await fetch('/api/syllabi/', {
            method: 'POST',
            headers: { 'X-CSRFToken': csrfToken() },
            body: formData
        });
        const result = await response.json();
        if (!response.ok) {
            li.textContent += ` — upload failed: ${result.error}`;
            continue;
        }
        li.textContent += ` — uploaded; read ${result.characters_read} characters; imported ${result.assignments.length} assignments`;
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

