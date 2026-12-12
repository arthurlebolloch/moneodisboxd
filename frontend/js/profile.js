document.addEventListener('DOMContentLoaded', async () => {
    const loggedUserId = requireLogin();
    if (!loggedUserId) return;

    // no id: the logged user's own profile
    const profileId = new URLSearchParams(window.location.search).get('id') || loggedUserId;
    const userPath = `/users/${encodeURIComponent(profileId)}`;

    const $ = (id) => document.getElementById(id);
    const followBtn = $('profile-follow-btn');
    const favoritesForm = $('favorites-form');
    const favoriteInputs = [...favoritesForm.querySelectorAll('.favorite-input')];
    const favoritesMsg = $('favorites-error');
    const diaryList = $('diary-list');

    let isMe = false;
    let isFollowing = false;

    // clear the HTML placeholders while loading
    $('profile-username').textContent = 'Loading...';
    $('profile-picture').src = FALLBACK_AVATAR;
    $('followers-count').textContent = '-';
    $('following-count').textContent = '-';
    followBtn.hidden = true;
    favoritesForm.hidden = true;
    favoriteInputs.forEach(input => { input.value = ''; });
    for (const id of ['favorites-list', 'diary-list', 'followers-list', 'following-list']) showMessage($(id), 'Loading...');

    // ------------------------------------------------------------ header + favorites
    async function loadProfile() {
        const profile = await fetchAPI(userPath);
        isMe = profile.is_me;
        isFollowing = profile.followed_by_me;

        document.title = `${profile.username} - MONEODISBOXD`;
        $('profile-username').textContent = profile.username;
        const avatar = $('profile-picture');
        avatar.dataset.fallback = 'avatar';
        avatar.alt = profile.username;
        avatar.src = mediaUrl(profile.profile_picture, FALLBACK_AVATAR);
        $('followers-count').textContent = profile.followers_count;
        $('following-count').textContent = profile.following_count;

        followBtn.hidden = isMe;
        $('nav-profile').classList.toggle('active', isMe);   // "Profile" in the nav is the logged user's one
        updateFollowButton();

        const favorites = profile.favorites || [];
        $('favorites-list').innerHTML = favorites.length
            ? favorites.map(f => filmCardHtml(f)).join('')
            : `<li class="muted">${isMe ? 'No favorite films yet: choose them below.' : 'No favorite films yet.'}</li>`;

        // the form to choose the favorites, only on your own profile, filled with the current ones
        favoritesForm.hidden = !isMe;
        if (isMe) {
            favoriteInputs.forEach((input, i) => {
                const film = favorites[i];
                input.value = film ? rememberFilm(film) : '';
            });
        }
    }

    // ---------------------------------------------------------------- follow
    function updateFollowButton() {
        followBtn.textContent = isFollowing ? 'Unfollow' : 'Follow';
        followBtn.className = isFollowing ? 'btn btn-orange' : 'btn btn-green';
    }

    followBtn.addEventListener('click', async () => {
        followBtn.disabled = true;
        try {
            if (isFollowing) {
                await fetchAPI(`/follows/${encodeURIComponent(profileId)}`, { method: 'DELETE' });
            } else {
                await fetchAPI('/follows', { method: 'POST', body: JSON.stringify({ followed_id: profileId }) });
            }
        } catch (error) {
            alert(`Could not ${isFollowing ? 'unfollow' : 'follow'} this user: ${error.message}`);
        }
        // real counts and lists from the API
        await Promise.all([loadProfile().catch(e => console.error('Error reloading profile:', e)), loadFollowLists()]);
        followBtn.disabled = false;
    });

    // ------------------------------------------------------- choose 4 favorites
    // Film ids come from GET /films?search=..., shown as suggestions ("Title (year)") under each input.
    const knownFilms = new Map();   // "Title (year)" -> film_id
    const datalist = document.createElement('datalist');
    datalist.id = 'favorite-suggestions';
    favoritesForm.appendChild(datalist);
    favoriteInputs.forEach(input => {
        input.setAttribute('list', datalist.id);
        input.autocomplete = 'off';
    });

    function filmLabel(film) {
        return film.year ? `${film.title} (${film.year})` : film.title;
    }

    function rememberFilm(film) {
        const label = filmLabel(film);
        knownFilms.set(label, film.film_id);
        return label;
    }

    let suggestTimer = null;
    favoritesForm.addEventListener('input', (e) => {
        if (!e.target.classList.contains('favorite-input')) return;
        const query = e.target.value.trim();
        clearTimeout(suggestTimer);
        if (query.length < 2 || knownFilms.has(query)) return;
        suggestTimer = setTimeout(async () => {
            try {
                const films = await fetchAPI(`/films?search=${encodeURIComponent(query)}&limit=10`);
                datalist.innerHTML = films.map(f => `<option value="${escapeHtml(rememberFilm(f))}"></option>`).join('');
            } catch (error) {
                console.error('Error searching films:', error);
            }
        }, 250);
    });

    // text of an input -> film id: a chosen suggestion, else an exact title, else the only result
    async function resolveFilm(text) {
        if (knownFilms.has(text)) return knownFilms.get(text);
        const films = await fetchAPI(`/films?search=${encodeURIComponent(text)}&limit=10`);
        const exact = films.filter(f => f.title.toLowerCase() === text.toLowerCase() || filmLabel(f) === text);
        if (exact.length === 1) return exact[0].film_id;
        if (films.length === 1) return films[0].film_id;
        throw new Error(films.length === 0
            ? `No film found for "${text}".`
            : `Several films match "${text}": choose one from the suggestions.`);
    }

    favoritesForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        favoritesMsg.textContent = '';
        favoritesMsg.classList.remove('success-message');
        const submitBtn = favoritesForm.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        try {
            const texts = favoriteInputs.map(input => input.value.trim()).filter(Boolean);
            const filmIds = [];
            for (const text of texts) filmIds.push(await resolveFilm(text));
            if (new Set(filmIds).size !== filmIds.length) throw new Error('The same film is chosen twice.');

            await fetchAPI(`${userPath}/favorites`, { method: 'PUT', body: JSON.stringify({ film_ids: filmIds }) });
            await loadProfile();
            favoritesMsg.classList.add('success-message');
            favoritesMsg.textContent = 'Favorites saved.';
        } catch (error) {
            favoritesMsg.textContent = error.message;
        } finally {
            submitBtn.disabled = false;
        }
    });

    // ------------------------------------------------------------------ diary
    function ratingOptions(selected) {
        const values = ['', '0.5', '1', '1.5', '2', '2.5', '3', '3.5', '4', '4.5', '5'];
        return values.map(v => {
            const label = v === '' ? 'No rating' : (starsText(v) || '½');
            const isSelected = (selected === null || selected === undefined) ? v === '' : Number(v) === Number(selected) && v !== '';
            return `<option value="${v}"${isSelected ? ' selected' : ''}>${label}</option>`;
        }).join('');
    }

    function diaryEntryHtml(d) {
        const film = d.film || {};
        const title = escapeHtml(film.title || 'Unknown film');
        const filmLink = film.film_id ? `film.html?id=${encodeURIComponent(film.film_id)}` : '#';
        const comments = d.comment_count ? `<p class="muted">${d.comment_count} comment${d.comment_count > 1 ? 's' : ''}</p>` : '';
        const ownerHtml = isMe ? `
            <form class="edit-form form-box" hidden>
                <div class="form-row">
                    <label>Rating (optional)</label>
                    <select name="rating">${ratingOptions(d.rating)}</select>
                </div>
                <div class="form-row">
                    <label>Review (optional)</label>
                    <textarea name="review_text" maxlength="5000">${escapeHtml(d.review_text || '')}</textarea>
                </div>
                <p class="error-message"></p>
                <button type="submit" class="btn btn-green btn-small">Save</button>
            </form>` : '';
        const actionsHtml = isMe ? `
            <div class="diary-actions">
                <button type="button" class="btn btn-blue btn-small diary-edit-btn">Edit</button>
                <button type="button" class="btn btn-orange btn-small diary-delete-btn">Delete</button>
            </div>` : '';

        return `
            <article class="diary-entry" data-entry-id="${escapeHtml(d.entry_id)}">
                <div class="diary-date">${escapeHtml(formatDate(d.watched_at))}</div>
                <a class="poster-small" href="${filmLink}">
                    <img src="${mediaUrl(film.poster)}" data-fallback="poster" alt="${title}">
                </a>
                <div class="diary-body">
                    <h3><a href="${filmLink}">${title}</a> <span class="year">${escapeHtml(film.year || '')}</span></h3>
                    ${d.rating ? `<p class="stars">${starsText(d.rating)}</p>` : ''}
                    ${d.review_text ? `<p class="review-text">${escapeHtml(d.review_text)}</p>` : ''}
                    ${comments}
                    ${ownerHtml}
                </div>
                ${actionsHtml}
            </article>`;
    }

    // The API sends the diary by pages (skip / limit): 50 entries first, then "Show more".
    const DIARY_PAGE = 50;
    let diaryShown = 0;
    const moreBtn = document.createElement('button');
    moreBtn.type = 'button';
    moreBtn.className = 'btn btn-blue btn-small show-more';
    moreBtn.textContent = 'Show more';
    moreBtn.hidden = true;
    diaryList.after(moreBtn);

    // `count` entries from `skip`, and whether there are more after them (one extra entry is asked for)
    async function fetchDiary(skip, count) {
        const page = await fetchAPI(`${userPath}/diary?skip=${skip}&limit=${count + 1}`);
        return { entries: page.slice(0, count), more: page.length > count };
    }

    // first page, or as many entries as already shown (reload after an edit or a delete)
    async function loadDiary() {
        const wanted = Math.max(DIARY_PAGE, diaryShown);
        try {
            let entries = [];
            let more = true;
            while (more && entries.length < wanted) {
                const page = await fetchDiary(entries.length, Math.min(DIARY_PAGE, wanted - entries.length));
                entries = entries.concat(page.entries);
                more = page.more;
            }
            diaryShown = entries.length;
            diaryList.innerHTML = entries.length ? entries.map(diaryEntryHtml).join('') : '<p class="muted">No diary entries yet.</p>';
            moreBtn.hidden = !more;
        } catch (error) {
            showMessage(diaryList, `Could not load the diary: ${error.message}`);
            moreBtn.hidden = true;
        }
    }

    moreBtn.addEventListener('click', async () => {
        moreBtn.disabled = true;
        try {
            const page = await fetchDiary(diaryShown, DIARY_PAGE);
            diaryList.insertAdjacentHTML('beforeend', page.entries.map(diaryEntryHtml).join(''));
            diaryShown += page.entries.length;
            moreBtn.hidden = !page.more;
        } catch (error) {
            alert(`Could not load more entries: ${error.message}`);
        } finally {
            moreBtn.disabled = false;
        }
    });

    // edit / delete (own profile only, the buttons are not rendered otherwise)
    diaryList.addEventListener('click', async (e) => {
        const article = e.target.closest('.diary-entry');
        if (!article) return;
        const entryId = article.dataset.entryId;

        if (e.target.closest('.diary-edit-btn')) {
            const form = article.querySelector('.edit-form');
            form.hidden = !form.hidden;
            return;
        }

        if (e.target.closest('.diary-delete-btn')) {
            if (!confirm('Delete this diary entry?')) return;
            try {
                await fetchAPI(`/diary-entries/${encodeURIComponent(entryId)}`, { method: 'DELETE' });
                loadDiary();
            } catch (error) {
                alert(`Could not delete the entry: ${error.message}`);
            }
        }
    });

    diaryList.addEventListener('submit', async (e) => {
        const form = e.target.closest('.edit-form');
        if (!form) return;
        e.preventDefault();
        const entryId = form.closest('.diary-entry').dataset.entryId;
        const rating = form.elements.rating.value;
        const reviewText = form.elements.review_text.value.trim();
        const errorMsg = form.querySelector('.error-message');
        errorMsg.textContent = '';
        form.querySelector('button[type="submit"]').disabled = true;
        try {
            // both fields are always sent: an empty one removes the rating / the review
            await fetchAPI(`/diary-entries/${encodeURIComponent(entryId)}`, {
                method: 'PUT',
                body: JSON.stringify({ rating: rating ? parseFloat(rating) : null, review_text: reviewText || null })
            });
            loadDiary();
        } catch (error) {
            errorMsg.textContent = error.message;
            form.querySelector('button[type="submit"]').disabled = false;
        }
    });

    // ------------------------------------------------------ followers / following
    async function loadFollowList(kind, emptyText) {
        const list = $(`${kind}-list`);
        try {
            const users = await fetchAPI(`${userPath}/${kind}?limit=200`);   // 200: API maximum (default 50)
            list.innerHTML = users.length ? users.map(u => userItemHtml(u)).join('') : `<li class="muted">${emptyText}</li>`;
        } catch (error) {
            showMessage(list, `Could not load the list: ${error.message}`);
        }
    }

    function loadFollowLists() {
        return Promise.all([
            loadFollowList('followers', 'No followers yet.'),
            loadFollowList('following', 'Not following anyone yet.'),
        ]);
    }

    // ---------------------------------------------------------------------- start
    try {
        await loadProfile();
    } catch (error) {
        document.querySelector('main').innerHTML = `
            <section>
                <h1>User not found</h1>
                <p class="error-message">${escapeHtml(error.message)}</p>
                <p><a href="index.html">Back to home</a></p>
            </section>`;
        return;
    }
    loadDiary();
    loadFollowLists();
});
