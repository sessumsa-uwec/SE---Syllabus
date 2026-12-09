const STORAGE_KEY = 'assignments';

const grid = document.getElementById('calendar-grid');
const monthLabel = document.getElementById('month-label');
const overlay = document.getElementById('popup-overlay');

const today = new Date();
let viewYear = today.getFullYear();
let viewMonth = today.getMonth(); // 0-11

async function loadAssignments() {
    const response = await fetch('/api/assignments/');
    if (!response.ok) throw new Error('Could not load assignments');
    return response.json();
}

// Build a "YYYY-MM-DD" key, matching what <input type="date"> saves
function dateKey(year, month, day) {
    const mm = String(month + 1).padStart(2, '0');
    const dd = String(day).padStart(2, '0');
    return `${year}-${mm}-${dd}`;
}

async function renderCalendar() {
    const assignments = await loadAssignments();

    // Group assignments by due date
    const byDate = {};
    for (const a of assignments) {
        if (!a.due) continue;
        (byDate[a.due] ||= []).push(a);
    }

    monthLabel.textContent = new Date(viewYear, viewMonth, 1)
        .toLocaleDateString(undefined, { month: 'long', year: 'numeric' });

    grid.innerHTML = '';

    const firstWeekday = new Date(viewYear, viewMonth, 1).getDay();
    const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();

    // Blank cells before the 1st
    for (let i = 0; i < firstWeekday; i++) {
        const blank = document.createElement('div');
        blank.className = 'day empty';
        grid.appendChild(blank);
    }

    for (let day = 1; day <= daysInMonth; day++) {
        const cell = document.createElement('div');
        cell.className = 'day';

        const isToday = day === today.getDate() &&
                        viewMonth === today.getMonth() &&
                        viewYear === today.getFullYear();
        if (isToday) cell.classList.add('today');

        const num = document.createElement('div');
        num.className = 'day-number';
        num.textContent = day;
        cell.appendChild(num);

        const items = byDate[dateKey(viewYear, viewMonth, day)] || [];
        for (const a of items) {
            const chip = document.createElement('button');
            chip.type = 'button';
            chip.className = 'chip';
            chip.textContent = a.name || '(untitled)';
            chip.addEventListener('click', () => openPopup(a));
            cell.appendChild(chip);
        }

        grid.appendChild(cell);
    }
}

function openPopup(a) {
    document.getElementById('popup-title').textContent = a.name || '(untitled)';

    // Split the date manually so time zones can't shift it by a day
    const [y, m, d] = a.due.split('-').map(Number);
    document.getElementById('popup-due').textContent =
        new Date(y, m - 1, d).toLocaleDateString(undefined,
            { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });

    document.getElementById('popup-weight').textContent =
        a.weight != null ? `${a.weight}%` : 'Not set';
    document.getElementById('popup-hours').textContent =
        a.hours != null ? `${a.hours} hrs` : 'Not set';
    document.getElementById('popup-start').textContent =
        a.suggested_start_at ? new Date(a.suggested_start_at).toLocaleString() : 'Not enough information';

    overlay.hidden = false;
}

function closePopup() {
    overlay.hidden = true;
}

document.getElementById('popup-close').addEventListener('click', closePopup);
overlay.addEventListener('click', (e) => {
    if (e.target === overlay) closePopup(); // click on the dark backdrop
});
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closePopup();
});

document.getElementById('prev-btn').addEventListener('click', () => {
    viewMonth--;
    if (viewMonth < 0) { viewMonth = 11; viewYear--; }
    renderCalendar();
});

document.getElementById('next-btn').addEventListener('click', () => {
    viewMonth++;
    if (viewMonth > 11) { viewMonth = 0; viewYear++; }
    renderCalendar();
});

renderCalendar().catch(console.error);
