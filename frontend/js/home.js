document.addEventListener('DOMContentLoaded', () => {
    const userId = requireLogin();
    if (!userId) return;

    const resultsSection = document.getElementById('search-results');
    const resultsTitle = document.getElementById('search-results-title');
    const resultsList = document.getElementById('search-results-list');
    resultsSection.hidden = true;   // only shown after a search

    // ---------------------------------------------------------------- trending
    async function loadTrending() {
        const list = document.getElementById('trending-list');
        showMessage(list, 'Loading...');
        try {
            const films = await fetchAPI('/films/trending');
            if (films.length === 0) return showMessage(list, 'No trending films this week yet.');
            list.innerHTML = films.map(f => filmCardHtml(f)).join('');
        } catch (error) {
            showMessage(list, `Could not load trending films: ${error.message}`);
        }
    }

    // ------------------------------------------------------- recommended films
    async function loadRecommendedFilms() {
        const list = document.getElementById('recommended-films-list');
        showMessage(list, 'Loading...');
        try {
            const films = await fetchAPI(`/users/${encodeURIComponent(userId)}/recommended-films`);
            if (films.length === 0) {
                return showMessage(list, 'No recommendations yet: rate, like or favorite some films, or follow other users.');
            }
            list.innerHTML = films.map(f => {
                const reasons = (f.reasons || []).join(', ');
                return filmCardHtml(f, reasons ? `<p class="reason">${escapeHtml(reasons)}</p>` : '');
            }).join('');
        } catch (error) {
            showMessage(list, `Could not load recommended films: ${error.message}`);
        }
    }

    // ------------------------------------------------------- recommended users
    async function loadRecommendedUsers() {
        const list = document.getElementById('recommended-users-list');
        showMessage(list, 'Loading...');
        try {
            const users = await fetchAPI(`/users/${encodeURIComponent(userId)}/recommended-users`);
            if (users.length === 0) return showMessage(list, 'No users to recommend yet.');
            list.innerHTML = users.map(u => userItemHtml(u,
                `<button type="button" class="btn btn-green btn-small follow-btn" data-user-id="${escapeHtml(u.user_id)}">Follow</button>`
            )).join('');
        } catch (error) {
            showMessage(list, `Could not load recommended users: ${error.message}`);
        }
    }

    // follow / unfollow a recommended user (one listener for the whole list)
    document.getElementById('recommended-users-list').addEventListener('click', async (e) => {
        const btn = e.target.closest('.follow-btn');
        if (!btn) return;
        const targetId = btn.dataset.userId;
        const following = btn.dataset.following === 'true';
        btn.disabled = true;
        try {
            if (following) {
                await fetchAPI(`/follows/${encodeURIComponent(targetId)}`, { method: 'DELETE' });
            } else {
                await fetchAPI('/follows', { method: 'POST', body: JSON.stringify({ followed_id: targetId }) });
            }
            btn.dataset.following = String(!following);
            btn.textContent = following ? 'Follow' : 'Unfollow';
            btn.className = `btn ${following ? 'btn-green' : 'btn-orange'} btn-small follow-btn`;
        } catch (error) {
            alert(`Could not ${following ? 'unfollow' : 'follow'} this user: ${error.message}`);
        } finally {
            btn.disabled = false;
        }
    });

    // ------------------------------------------------------ search and browse
    async function showResults(query, title, emptyText = 'No films found.') {
        resultsSection.hidden = false;
        resultsTitle.textContent = title;
        showMessage(resultsList, 'Searching...');
        try {
            const films = await fetchAPI(`/films?${query}&limit=200`);   // 200: API maximum (default 50)
            if (films.length === 0) return showMessage(resultsList, emptyText);
            resultsList.innerHTML = films.map(f => filmCardHtml(f)).join('');
        } catch (error) {
            showMessage(resultsList, `Search failed: ${error.message}`);
        }
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }

    function browse(type, name) {
        // the API matches the full name only (case ignored): "Drama" works, "Dram" does not
        showResults(`${type}=${encodeURIComponent(name)}`, `Films of the ${type} "${name}"`,
            `No films found. Type the full ${type} name (e.g. ${type === 'genre' ? '"Drama"' : '"time travel"'}), ` +
            `or click a ${type} on a film page to see the names used.`);
    }

    document.getElementById('search-form').addEventListener('submit', (e) => {
        e.preventDefault();
        const title = document.getElementById('search-title').value.trim();
        if (title) showResults(`search=${encodeURIComponent(title)}`, `Results for "${title}"`);
    });

    document.getElementById('browse-form').addEventListener('submit', (e) => {
        e.preventDefault();
        const type = document.getElementById('browse-type').value;
        const name = document.getElementById('browse-name').value.trim();
        if (name) browse(type, name);
    });

    // opened from a genre / theme link of film.html: index.html?genre=... or index.html?theme=...
    const params = new URLSearchParams(window.location.search);
    for (const type of ['genre', 'theme']) {
        const name = params.get(type);
        if (name) {
            document.getElementById('browse-type').value = type;
            document.getElementById('browse-name').value = name;
            browse(type, name);
            break;
        }
    }

    loadTrending();
    loadRecommendedFilms();
    loadRecommendedUsers();
});
