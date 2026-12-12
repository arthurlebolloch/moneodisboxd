document.addEventListener('DOMContentLoaded', async () => {
    if (!requireLogin()) return;

    const personId = new URLSearchParams(window.location.search).get('id');
    if (!personId) {
        window.location.href = 'index.html';
        return;
    }

    const $ = (id) => document.getElementById(id);
    const actedList = $('acted-in-list');
    const workedList = $('worked-on-list');

    // clear the HTML placeholders while loading
    $('person-name').textContent = 'Loading...';
    $('person-birth-date').parentElement.hidden = true;
    $('person-biography').textContent = '';
    $('person-photo').src = FALLBACK_PHOTO;
    showMessage(actedList, 'Loading...');
    showMessage(workedList, 'Loading...');

    // one card per film, the characters / roles joined ("Director, Writer")
    // the person page has no poster path for its films: posters are stored as media/posters/{film_id}.jpg
    function filmCards(films, detailKey, prefix, emptyText) {
        const byFilm = new Map();
        for (const f of films || []) {
            if (!byFilm.has(f.film_id)) byFilm.set(f.film_id, { ...f, poster: `posters/${f.film_id}.jpg`, details: [] });
            if (f[detailKey]) byFilm.get(f.film_id).details.push(f[detailKey]);
        }
        if (byFilm.size === 0) return `<li class="muted">${emptyText}</li>`;
        return [...byFilm.values()].map(f => filmCardHtml(f,
            f.details.length ? `<p class="muted">${prefix}${escapeHtml(f.details.join(', '))}</p>` : ''
        )).join('');
    }

    try {
        const person = await fetchAPI(`/people/${encodeURIComponent(personId)}`);

        document.title = `${person.name} - MONEODISBOXD`;
        $('person-name').textContent = person.name || 'Unknown';
        $('person-biography').textContent = person.biography || 'No biography available.';
        if (person.birth_date) {
            $('person-birth-date').textContent = formatDate(person.birth_date);
            $('person-birth-date').parentElement.hidden = false;
        }

        const photo = $('person-photo');
        photo.dataset.fallback = 'photo';
        photo.alt = person.name || '';
        photo.src = mediaUrl(person.photo, FALLBACK_PHOTO);

        actedList.innerHTML = filmCards(person.acted_in, 'character', 'as ', 'No acting roles.');
        workedList.innerHTML = filmCards(person.worked_on, 'role', '', 'No crew roles.');
    } catch (error) {
        $('person-name').textContent = 'Person not found';
        $('person-biography').textContent = error.message;
        showMessage(actedList, '-');
        showMessage(workedList, '-');
    }
});
