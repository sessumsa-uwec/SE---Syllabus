const listEl = document.getElementById('assignment-list');
const emptyMsg = document.getElementById('empty-msg');
const editor = document.getElementById('editor');
const form = document.getElementById('edit-form');
const nameInput = document.getElementById('name');
const typeInput = document.getElementById('assignment-type');
const dueInput = document.getElementById('due');
const weightInput = document.getElementById('weight');
const hoursInput = document.getElementById('hours');
const saveStatus = document.getElementById('save-status');
const saveButton = form.querySelector('button[type="submit"]');

let assignments = [];
let selectedId = null;

function csrfToken() {
    return document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
}

async function api(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken(), ...(options.headers || {}) }
    });
    if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        throw new Error(result.error || `Request failed (${response.status}).`);
    }
    return response.status === 204 ? null : response.json();
}

async function loadAssignments() {
    assignments = await api('/api/assignments/');
    renderList();
}

function renderList() {
    listEl.innerHTML = '';
    emptyMsg.hidden = assignments.length > 0;
    for (const assignment of assignments) {
        const li = document.createElement('li');
        li.dataset.id = assignment.id;
        if (assignment.id === selectedId) li.classList.add('selected');
        const title = document.createElement('div');
        title.className = 'a-name';
        title.textContent = assignment.name || '(untitled)';
        const meta = document.createElement('div');
        meta.className = 'a-meta';
        const startText = assignment.suggested_start_at
            ? new Date(assignment.suggested_start_at).toLocaleString()
            : 'set a due date and hours';
        meta.textContent = `Start: ${startText} · Due: ${assignment.due || 'not set'} · ${assignment.weight ?? '?'}% · ${assignment.hours ?? '?'} hrs`;
        li.append(title, meta);
        li.addEventListener('click', () => selectAssignment(assignment.id));
        listEl.appendChild(li);
    }
}

function selectAssignment(id) {
    selectedId = id;
    const assignment = assignments.find(item => item.id === id);
    if (!assignment) return;
    saveStatus.hidden = true;
    nameInput.value = assignment.name ?? '';
    typeInput.value = assignment.assignment_type ?? 'task';
    dueInput.value = assignment.due ?? '';
    weightInput.value = assignment.weight ?? '';
    hoursInput.value = assignment.hours ?? '';
    editor.hidden = false;
    renderList();
}

function closeEditor() {
    selectedId = null;
    editor.hidden = true;
    renderList();
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    saveButton.disabled = true;
    saveButton.textContent = 'Saving...';
    saveStatus.hidden = true;
    const body = {
        name: nameInput.value.trim(),
        assignment_type: typeInput.value,
        due: dueInput.value,
        weight: weightInput.value === '' ? null : Number(weightInput.value),
        hours: hoursInput.value === '' ? null : Number(hoursInput.value)
    };
    try {
        const updated = await api(`/api/assignments/${selectedId}/`, { method: 'PUT', body: JSON.stringify(body) });
        assignments = assignments.map(item => item.id === updated.id ? updated : item);
        nameInput.value = updated.name;
        typeInput.value = updated.assignment_type;
        dueInput.value = updated.due;
        weightInput.value = updated.weight ?? '';
        hoursInput.value = updated.hours ?? '';
        renderList();
        saveStatus.className = 'save-status';
        saveStatus.textContent = 'Assignment saved.';
        saveStatus.hidden = false;
    } catch (error) {
        saveStatus.className = 'save-status error';
        saveStatus.textContent = `Save failed: ${error.message}`;
        saveStatus.hidden = false;
    } finally {
        saveButton.disabled = false;
        saveButton.textContent = 'Save';
    }
});

document.getElementById('delete-btn').addEventListener('click', async () => {
    try {
        await api(`/api/assignments/${selectedId}/`, { method: 'DELETE' });
        assignments = assignments.filter(item => item.id !== selectedId);
        closeEditor();
    } catch (error) { console.error(error); }
});

document.getElementById('close-btn').addEventListener('click', closeEditor);

document.getElementById('add-btn').addEventListener('click', async () => {
    try {
        const assignment = await api('/api/assignments/', {
            method: 'POST',
            body: JSON.stringify({ name: 'New assignment', assignment_type: 'task', due: '', weight: null, hours: null })
        });
        assignments.push(assignment);
        selectAssignment(assignment.id);
    } catch (error) { console.error(error); }
});

loadAssignments().catch(console.error);
