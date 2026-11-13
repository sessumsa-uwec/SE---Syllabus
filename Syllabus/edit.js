const STORAGE_KEY = 'assignments';

const listEl = document.getElementById('assignment-list');
const emptyMsg = document.getElementById('empty-msg');
const editor = document.getElementById('editor');
const form = document.getElementById('edit-form');

const nameInput = document.getElementById('name');
const dueInput = document.getElementById('due');
const weightInput = document.getElementById('weight');
const hoursInput = document.getElementById('hours');

let assignments = loadAssignments();
let selectedId = null;

function loadAssignments() {
    try {
        const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
        if (Array.isArray(saved)) return saved;
    } catch (e) {}
    // Sample data so you can see it working. Delete this once Import saves real data.
    return [
        { id: 1, name: 'Midterm Exam', due: '2026-10-20', weight: 25, hours: 10 },
        { id: 2, name: 'Research Paper', due: '2026-11-30', weight: 20, hours: 15 },
        { id: 3, name: 'Weekly Quiz 4', due: '2026-11-18', weight: 5, hours: 1 }
    ];
}

function save() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(assignments));
}

function renderList() {
    listEl.innerHTML = '';
    emptyMsg.hidden = assignments.length > 0;

    for (const a of assignments) {
        const li = document.createElement('li');
        li.dataset.id = a.id;
        if (a.id === selectedId) li.classList.add('selected');

        const title = document.createElement('div');
        title.className = 'a-name';
        title.textContent = a.name || '(untitled)';

        const meta = document.createElement('div');
        meta.className = 'a-meta';
        meta.textContent =
            `Due: ${a.due || 'not set'} · ${a.weight ?? '?'}% · ${a.hours ?? '?'} hrs`;

        li.append(title, meta);
        li.addEventListener('click', () => selectAssignment(a.id));
        listEl.appendChild(li);
    }
}

function selectAssignment(id) {
    selectedId = id;
    const a = assignments.find(x => x.id === id);
    if (!a) return;

    nameInput.value = a.name ?? '';
    dueInput.value = a.due ?? '';
    weightInput.value = a.weight ?? '';
    hoursInput.value = a.hours ?? '';

    editor.hidden = false;
    renderList();
}

function closeEditor() {
    selectedId = null;
    editor.hidden = true;
    renderList();
}

form.addEventListener('submit', (e) => {
    e.preventDefault();
    const a = assignments.find(x => x.id === selectedId);
    if (!a) return;

    a.name = nameInput.value.trim();
    a.due = dueInput.value;
    a.weight = weightInput.value === '' ? null : Number(weightInput.value);
    a.hours = hoursInput.value === '' ? null : Number(hoursInput.value);

    save();
    renderList();
});

document.getElementById('delete-btn').addEventListener('click', () => {
    assignments = assignments.filter(x => x.id !== selectedId);
    save();
    closeEditor();
});

document.getElementById('close-btn').addEventListener('click', closeEditor);

document.getElementById('add-btn').addEventListener('click', () => {
    console.log('add clicked');
    const newAssignment = { id: Date.now(), name: 'New assignment', due: '', weight: null, hours: null };
    assignments.push(newAssignment);
    save();
    selectAssignment(newAssignment.id);
});

renderList();