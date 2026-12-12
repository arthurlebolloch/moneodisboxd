document.addEventListener('DOMContentLoaded', () => {
    if (!requireLogin()) return;

    const filmId = new URLSearchParams(window.location.search).get('id');
    if (!filmId) {
        window.location.href = 'index.html';
        return;
    }
    const filmPath = `/films/${encodeURIComponent(filmId)}`;

    const $ = (id) => document.getElementById(id);
    const likeBtn = $('film-like-btn');
    let isLiked = false;

    // ------------------------------------------------------------ film details
    function tags(values, linkType = null) {
        return (values || []).map(v => linkType
            ? `<a class="tag" href="index.html?${linkType}=${encodeURIComponent(v)}">${escapeHtml(v)}</a>`
            : `<span class="tag">${escapeHtml(v)}</span>`
        ).join('') || '<span class="muted">-</span>';
    }

    // one chip per person, their characters / roles joined ("Director, Writer")
    function peopleChips(entries, detailKey) {
        const people = new Map();
        for (const p of entries || []) {
            if (!people.has(p.person_id)) people.set(p.person_id, { ...p, details: [] });
            if (p[detailKey]) people.get(p.person_id).details.push(p[detailKey]);
        }
        if (people.size === 0) return '<li class="muted">No information.</li>';
        // the film document has no photo path for cast and crew: photos are stored as media/people/{person_id}.jpg
        return [...people.values()].map(p => `
            <li>
                <a class="person-chip" href="person.html?id=${encodeURIComponent(p.person_id)}">
                    <img src="${mediaUrl(`people/${p.person_id}.jpg`)}" data-fallback="avatar" alt="${escapeHtml(p.name)}">
                    <p>${escapeHtml(p.name)}<br><span class="muted">${escapeHtml(p.details.join(', '))}</span></p>
                </a>
            </li>
        `).join('');
    }

    function releaseType(type) {
        const t = String(type || '').replace(/_/g, ' ');
        return t.charAt(0).toUpperCase() + t.slice(1);
    }

    function showStats(film) {
        const avg = film.average_rating;
        $('film-stars').textContent = starsText(avg === null ? null : Math.round(avg * 2) / 2);
        $('film-average').textContent = avg === null || avg === undefined ? 'No ratings yet' : avg.toFixed(1);
        $('film-rating-count').textContent = (film.rating_count || 0).toLocaleString('en-US');
        $('film-like-count').textContent = (film.like_count || 0).toLocaleString('en-US');
        isLiked = !!film.liked_by_me;
        updateLikeButton();
    }

    async function loadFilm() {
        let film;
        try {
            film = await fetchAPI(filmPath);
        } catch (error) {
            document.querySelector('main').innerHTML = `
                <section>
                    <h1>Film not found</h1>
                    <p class="error-message">${escapeHtml(error.message)}</p>
                    <p><a href="index.html">Back to home</a></p>
                </section>`;
            return false;
        }

        document.title = `${film.title} - MONEODISBOXD`;
        $('film-title').textContent = film.title || '';
        $('film-year').textContent = film.year || '';
        $('film-synopsis').textContent = film.synopsis || 'No synopsis available.';
        const poster = $('film-poster');
        poster.dataset.fallback = 'poster';
        poster.alt = `${film.title} poster`;
        poster.src = mediaUrl(film.poster);
        showStats(film);

        $('cast-list').innerHTML = peopleChips(film.cast, 'character');
        $('crew-list').innerHTML = peopleChips(film.crew, 'role');

        $('film-studios').innerHTML = tags(film.studios);
        $('film-countries').innerHTML = tags(film.countries);
        $('film-primary-language').innerHTML = tags(film.languages?.primary ? [film.languages.primary] : []);
        $('film-spoken-languages').innerHTML = tags(film.languages?.spoken);
        $('film-genres').innerHTML = tags(film.genres, 'genre');
        $('film-themes').innerHTML = tags(film.themes, 'theme');

        const releases = film.releases || [];
        $('film-releases').innerHTML = releases.length
            ? releases.map(r => `
                <tr>
                    <td>${escapeHtml(releaseType(r.type))}</td>
                    <td>${escapeHtml(r.country || '-')}</td>
                    <td>${escapeHtml(formatDate(r.date) || '-')}</td>
                    <td>${escapeHtml(r.classification || '-')}</td>
                </tr>`).join('')
            : '<tr><td colspan="4" class="muted">No release information.</td></tr>';
        return true;
    }

    // refresh only the counters (after a rating or a like)
    async function reloadStats() {
        try { showStats(await fetchAPI(filmPath)); } catch (error) { console.error('Error reloading stats:', error); }
    }

    // ---------------------------------------------------------------- film like
    function updateLikeButton() {
        likeBtn.textContent = isLiked ? '♥ Unlike' : '♥ Like';
    }

    likeBtn.addEventListener('click', async () => {
        likeBtn.disabled = true;
        try {
            const result = isLiked
                ? await fetchAPI(`/likes/film/${encodeURIComponent(filmId)}`, { method: 'DELETE' })
                : await fetchAPI('/likes', { method: 'POST', body: JSON.stringify({ target_type: 'film', target_id: filmId }) });
            isLiked = result.liked;
            $('film-like-count').textContent = result.like_count.toLocaleString('en-US');
            updateLikeButton();
        } catch (error) {
            alert(`Could not update the like: ${error.message}`);
            reloadStats();   // e.g. liked meanwhile in another tab: show the real state
        } finally {
            likeBtn.disabled = false;
        }
    });

    // ------------------------------------------------------------- add to diary
    const diaryForm = $('diary-form');
    const diaryMsg = $('diary-error');
    const watchedInput = $('diary-watched-at');
    watchedInput.max = todayLocal();

    diaryForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const rating = $('diary-rating').value;
        const reviewText = $('diary-review').value.trim();

        // film_id is a string in the API; empty optional fields are left out
        const payload = { film_id: String(filmId) };
        // no date: today in the user's time zone (the API default would be the UTC day)
        payload.watched_at = watchedInput.value || todayLocal();
        if (rating) payload.rating = parseFloat(rating);
        if (reviewText) payload.review_text = reviewText;

        diaryMsg.textContent = '';
        diaryMsg.classList.remove('success-message');
        const submitBtn = diaryForm.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        try {
            const result = await fetchAPI('/diary-entries', { method: 'POST', body: JSON.stringify(payload) });
            diaryForm.reset();
            diaryMsg.classList.add('success-message');
            diaryMsg.textContent = result.is_review ? 'Added to your diary, with your review.' : 'Added to your diary.';
            reloadStats();
            loadReviews();
        } catch (error) {
            diaryMsg.textContent = error.message;
        } finally {
            submitBtn.disabled = false;
        }
    });

    // ------------------------------------------------------------------ reviews
    function reviewHtml(r) {
        const name = escapeHtml(r.username || 'User');
        const comments = (r.comments || []).map(c => `
            <li class="comment">
                <p><a href="profile.html?id=${encodeURIComponent(c.user_id)}">${escapeHtml(c.username || 'User')}</a> ${escapeHtml(c.text)}</p>
            </li>`).join('');
        return `
            <article class="review" data-review-id="${escapeHtml(r.review_id)}" data-liked="${r.liked_by_me ? 'true' : 'false'}">
                <img class="avatar" src="${mediaUrl(r.profile_picture, FALLBACK_AVATAR)}" data-fallback="avatar" alt="${name}">
                <div class="review-body">
                    <div class="review-meta">
                        <a href="profile.html?id=${encodeURIComponent(r.user_id)}">${name}</a>
                        <span class="stars">${starsText(r.rating)}</span>
                        <span class="muted">${escapeHtml(formatDate(r.created_at))}</span>
                    </div>
                    <p class="review-text">${escapeHtml(r.review_text)}</p>
                    <div class="review-actions">
                        <button type="button" class="btn btn-orange btn-small review-like-btn">${r.liked_by_me ? '♥ Unlike' : '♥ Like'}</button>
                        <span class="likes"><span class="review-like-count">${r.like_count || 0}</span> likes</span>
                    </div>
                    <ul class="comments">${comments}</ul>
                    <form class="comment-form form-inline">
                        <input type="text" name="text" placeholder="Write a comment..." maxlength="1000" required>
                        <button type="submit" class="btn btn-small">Comment</button>
                    </form>
                    <p class="error-message comment-error"></p>
                </div>
            </article>`;
    }

    async function loadReviewList(kind) {
        const container = $(`${kind}-reviews-list`);
        try {
            const reviews = await fetchAPI(`${filmPath}/reviews/${kind}`);
            container.innerHTML = reviews.length ? reviews.map(reviewHtml).join('') : '<p class="muted">No reviews yet.</p>';
        } catch (error) {
            showMessage(container, `Could not load the reviews: ${error.message}`);
        }
    }

    function loadReviews() {
        return Promise.all([loadReviewList('popular'), loadReviewList('recent')]);
    }

    // likes and comments of reviews, one listener per list
    for (const kind of ['popular', 'recent']) {
        const container = $(`${kind}-reviews-list`);

        container.addEventListener('click', async (e) => {
            const btn = e.target.closest('.review-like-btn');
            if (!btn) return;
            const article = btn.closest('.review');
            const reviewId = article.dataset.reviewId;
            const liked = article.dataset.liked === 'true';
            btn.disabled = true;
            try {
                if (liked) {
                    await fetchAPI(`/likes/review/${encodeURIComponent(reviewId)}`, { method: 'DELETE' });
                } else {
                    await fetchAPI('/likes', { method: 'POST', body: JSON.stringify({ target_type: 'review', target_id: reviewId }) });
                }
            } catch (error) {
                article.querySelector('.comment-error').textContent = `Could not update the like: ${error.message}`;
            }
            loadReviews();   // the review can be in both lists, and the popular order changes
        });

        container.addEventListener('submit', async (e) => {
            const form = e.target.closest('.comment-form');
            if (!form) return;
            e.preventDefault();
            const article = form.closest('.review');
            const input = form.querySelector('input[name="text"]');
            const text = input.value.trim();
            if (!text) return;
            form.querySelector('button').disabled = true;
            try {
                await fetchAPI(`/diary-entries/${encodeURIComponent(article.dataset.reviewId)}/comments`, {
                    method: 'POST',
                    body: JSON.stringify({ text })
                });
                loadReviews();
            } catch (error) {
                article.querySelector('.comment-error').textContent = `Could not post the comment: ${error.message}`;
                form.querySelector('button').disabled = false;
            }
        });
    }

    // ---------------------------------------------------------------------- start
    // clear the HTML placeholders while loading
    for (const id of ['cast-list', 'crew-list']) showMessage($(id), 'Loading...');
    for (const id of ['popular-reviews-list', 'recent-reviews-list']) showMessage($(id), 'Loading...');
    $('film-releases').innerHTML = '';
    $('film-title').textContent = 'Loading...';
    for (const id of ['film-year', 'film-synopsis', 'film-stars', 'film-average', 'film-rating-count', 'film-like-count']) {
        $(id).textContent = '';
    }
    for (const id of ['film-studios', 'film-countries', 'film-primary-language', 'film-spoken-languages', 'film-genres', 'film-themes']) {
        $(id).innerHTML = '';
    }
    $('film-poster').src = FALLBACK_POSTER;

    loadFilm().then(found => { if (found) loadReviews(); });
});
