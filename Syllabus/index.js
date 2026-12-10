const ASSIGNMENTS_KEY = 'assignments';
const EVENTS_KEY = 'events';

async function load(key) {
    const url = key === 'assignments' ? '/api/assignments/' : '/api/events/';
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Could not load ${key}`);
    return response.json();
}

// Midnight today, local time
function startOfToday() {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

// "2026-11-18" -> local Date (avoids the time-zone off-by-one of new Date("2026-11-18"))
function parseDate(str) {
    const [y, m, d] = str.split('-').map(Number);
    return new Date(y, m - 1, d);
}

function formatTime(t) {
    if (!t) return '';
    const [h, m] = t.split(':').map(Number);
    const suffix = h >= 12 ? 'PM' : 'AM';
    return `${h % 12 || 12}:${String(m).padStart(2, '0')} ${suffix}`;
}

function makeItem(titleText, metaText, className) {
    const li = document.createElement('li');
    if (className) li.className = className;

    const title = document.createElement('div');
    title.className = 'item-title';
    title.textContent = titleText;

    const meta = document.createElement('div');
    meta.className = 'item-meta';
    meta.textContent = metaText;

    li.append(title, meta);
    return li;
}

/* ---------- Upcoming deadlines: due within the next 7 days ---------- */
async function renderDeadlines() {
    const list = document.getElementById('deadline-list');
    const today = startOfToday();
    const MS_PER_DAY = 24 * 60 * 60 * 1000;

    const upcoming = (await load(ASSIGNMENTS_KEY))
        .filter(a => a.due)
        .map(a => ({
            a,
            date: parseDate(a.due),
            daysAway: Math.round((parseDate(a.due) - today) / MS_PER_DAY)
        }))
        .filter(x => x.daysAway >= 0 && x.daysAway <= 7)
        .sort((x, y) => x.date - y.date);

    list.innerHTML = '';
    document.getElementById('no-deadlines').hidden = upcoming.length > 0;

    for (const { a, date, daysAway } of upcoming) {
        const when = daysAway === 0 ? 'Today'
                   : daysAway === 1 ? 'Tomorrow'
                   : `In ${daysAway} days`;
        const dateText = date.toLocaleDateString(undefined,
            { weekday: 'short', month: 'short', day: 'numeric' });

        const details = [`${when} (${dateText})`];
        if (a.weight != null) details.push(`${a.weight}% of grade`);
        if (a.hours != null) details.push(`~${a.hours} hrs`);
        const typeClass = `type-${a.assignment_type || 'task'}`;
        const soonClass = daysAway <= 1 ? 'soon' : '';

        list.appendChild(makeItem(
            a.name || '(untitled)',
            details.join(' · '),
            `${typeClass} ${soonClass}`.trim()
        ));
    }
}

/* ---------- Reminders: today's classes, work, activities, study time ---------- */
async function renderReminders() {
    const list = document.getElementById('reminder-list');
    const today = startOfToday();
    const todayKey = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

    document.getElementById('reminder-date').textContent =
        today.toLocaleDateString(undefined,
            { weekday: 'long', month: 'long', day: 'numeric' });

    // An event is either weekly (days: [1,3,5], 0 = Sunday) or one-time (date: "YYYY-MM-DD")
    const [events, assignments] = await Promise.all([load(EVENTS_KEY), load(ASSIGNMENTS_KEY)]);
    const assignmentReminders = assignments
        .filter(a => a.due)
        .flatMap(a => [
            ...(a.suggested_start ? [{ title: `Start: ${a.name}`, date: a.suggested_start, type: 'study', start: '' }] : []),
            { title: a.name, date: a.due, type: a.assignment_type || 'task', start: '' }
        ]);
    const todays = events.concat(assignmentReminders)
        .filter(ev => (Array.isArray(ev.days) && ev.days.includes(today.getDay())) ||
                      ev.date === todayKey)
        .sort((a, b) => (a.start || '').localeCompare(b.start || ''));

    list.innerHTML = '';
    document.getElementById('no-reminders').hidden = todays.length > 0;

    const labels = {
        class: 'Class',
        work: 'Work',
        extracurricular: 'Activity',
        study: 'Study',
        task: 'Task',
        quiz: 'Quiz',
        test: 'Test',
        project: 'Project',
        paper: 'Paper',
        lab: 'Lab',
        presentation: 'Presentation',
        other: 'Other'
    };

    for (const ev of todays) {
        const timeText = ev.start
            ? (ev.end ? `${formatTime(ev.start)} – ${formatTime(ev.end)}` : formatTime(ev.start))
            : 'All day';
        const label = labels[ev.type] || 'Event';

        list.appendChild(makeItem(
            ev.title || '(untitled)',
            `${label} · ${timeText}`,
            `type-${ev.type}`
        ));
    }
}

Promise.all([renderDeadlines(), renderReminders()]).catch(console.error);
