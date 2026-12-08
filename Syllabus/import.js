const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const fileList = document.getElementById('file-list');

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
}

