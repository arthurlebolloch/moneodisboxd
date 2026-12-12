document.addEventListener('DOMContentLoaded', async () => {
    const token = localStorage.getItem('token');
    if (!token) {
        window.location.href = 'login.html';
        return;
    }

    const urlParams = new URLSearchParams(window.location.search);
    const filmId = urlParams.get('id');

    if (!filmId) {
        window.location.href = 'index.html';
        return;
    }

    const fallbackPoster = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='450'%3E%3Crect width='100%25' height='100%25' fill='%232a2a2a'/%3E%3Ctext x='50%25' y='50%25' fill='%23888' font-family='sans-serif' font-size='18' text-anchor='middle'%3ENo Poster%3C/text%3E%3C/svg%3E";
    const fallbackAvatar = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100'%3E%3Crect width='100%25' height='100%25' fill='%23444'/%3E%3C/svg%3E";

    const likeBtn = document.getElementById('film-like-btn');
    const likeCountElement = document.getElementById('film-like-count');
    let isLiked = false;

    try {
        const film = await fetchAPI(`/films/${filmId}`);
        
        document.getElementById('film-title').textContent = film.title || '';
        document.getElementById('film-year').textContent = film.year || '';
        document.getElementById('film-synopsis').textContent = film.synopsis || '';
        document.getElementById('film-average').textContent = film.average_rating ? film.average_rating.toFixed(1) : '0.0';
        document.getElementById('film-rating-count').textContent = film.rating_count || 0;
        document.getElementById('film-like-count').textContent = film.like_count || 0;

        const posterImg = document.getElementById('film-poster');
        if (posterImg && film.poster) {
            posterImg.src = `http://localhost:8000/media/${film.poster}`;
            posterImg.onerror = () => { posterImg.src = fallbackPoster; };
        }

        isLiked = film.liked_by_me || film.user_has_liked || false;
        updateLikeButtonUI();

        const castList = document.getElementById('cast-list');
        if (castList && film.cast && film.cast.length > 0) {
            castList.innerHTML = film.cast.map(c => {
                const personPhoto = c.photo ? `http://localhost:8000/media/${c.photo}` : fallbackAvatar;
                return `
                    <li>
                        <a class="person-chip" href="person.html?id=${c.person_id || c.id}">
                            <img src="${personPhoto}" onerror="this.src='${fallbackAvatar}'" alt="${c.name}">
                            <p>${c.name}<br><span class="muted">${c.character || ''}</span></p>
                        </a>
                    </li>
                `;
            }).join('');
        }

        const crewList = document.getElementById('crew-list');
        if (crewList && film.crew && film.crew.length > 0) {
            crewList.innerHTML = film.crew.map(c => {
                const personPhoto = c.photo ? `http://localhost:8000/media/${c.photo}` : fallbackAvatar;
                return `
                    <li>
                        <a class="person-chip" href="person.html?id=${c.person_id || c.id}">
                            <img src="${personPhoto}" onerror="this.src='${fallbackAvatar}'" alt="${c.name}">
                            <p>${c.name}<br><span class="muted">${c.role || ''}</span></p>
                        </a>
                    </li>
                `;
            }).join('');
        }

        const studiosEl = document.getElementById('film-studios');
        if (studiosEl && film.studios) {
            studiosEl.innerHTML = film.studios.map(s => `<span class="tag">${s}</span>`).join('');
        }

        const countriesEl = document.getElementById('film-countries');
        if (countriesEl && film.countries) {
            countriesEl.innerHTML = film.countries.map(c => `<span class="tag">${c}</span>`).join('');
        }

        const primaryLangEl = document.getElementById('film-primary-language');
        if (primaryLangEl && film.languages && film.languages.primary) {
            primaryLangEl.innerHTML = `<span class="tag">${film.languages.primary}</span>`;
        }

        const spokenLangEl = document.getElementById('film-spoken-languages');
        if (spokenLangEl && film.languages && film.languages.spoken) {
            spokenLangEl.innerHTML = film.languages.spoken.map(l => `<span class="tag">${l}</span>`).join('');
        }

        const genresEl = document.getElementById('film-genres');
        if (genresEl && film.genres) {
            genresEl.innerHTML = film.genres.map(g => `<a class="tag" href="index.html?genre=${encodeURIComponent(g)}">${g}</a>`).join('');
        }

        const themesEl = document.getElementById('film-themes');
        if (themesEl && film.themes) {
            themesEl.innerHTML = film.themes.map(t => `<a class="tag" href="index.html?theme=${encodeURIComponent(t)}">${t}</a>`).join('');
        }

        const releasesEl = document.getElementById('film-releases');
        if (releasesEl && film.releases) {
            releasesEl.innerHTML = film.releases.map(r => `
                <tr>
                    <td>${r.type || ''}</td>
                    <td>${r.country || ''}</td>
                    <td>${r.date || ''}</td>
                    <td>${r.classification || '-'}</td>
                </tr>
            `).join('');
        }

    } catch (error) {
        console.error("Error loading film:", error);
    }

    if (likeBtn) {
        likeBtn.addEventListener('click', async () => {
            try {
                if (!isLiked) {
                    await fetchAPI('/likes', {
                        method: 'POST',
                        body: JSON.stringify({ target_type: 'film', target_id: filmId })
                    });
                    isLiked = true;
                    if (likeCountElement) likeCountElement.textContent = parseInt(likeCountElement.textContent || 0) + 1;
                } else {
                    await fetchAPI(`/likes/film/${filmId}`, { method: 'DELETE' });
                    isLiked = false;
                    if (likeCountElement) likeCountElement.textContent = Math.max(0, parseInt(likeCountElement.textContent || 0) - 1);
                }
                updateLikeButtonUI();
            } catch (error) {
                console.error("Error toggling film like:", error);
            }
        });
    }

    function updateLikeButtonUI() {
        if (!likeBtn) return;
        if (isLiked) {
            likeBtn.textContent = "Unlike";
            likeBtn.style.color = "red";
        } else {
            likeBtn.textContent = "Like";
            likeBtn.style.color = "";
        }
    }

    const diaryForm = document.getElementById('diary-form');
    if (diaryForm) {
        diaryForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const watchedAt = document.getElementById('diary-watched-at').value;
            const ratingValue = document.getElementById('diary-rating').value;
            const reviewText = document.getElementById('diary-review').value;
            const errorMsg = document.getElementById('diary-error');

            const payload = {
                film_id: parseInt(filmId),
                watched_at: watchedAt || new Date().toISOString().split('T')[0],
                rating: ratingValue ? parseFloat(ratingValue) : null,
                review_text: reviewText || null
            };

            errorMsg.textContent = '';

            try {
                await fetchAPI('/diary-entries', {
                    method: 'POST',
                    body: JSON.stringify(payload)
                });
                window.location.reload();
            } catch (error) {
                errorMsg.textContent = error.message;
            }
        });
    }

    async function loadReviews() {
        try {
            const popular = await fetchAPI(`/films/${filmId}/reviews/popular`);
            renderReviews('popular-reviews-list', popular);
            
            const recent = await fetchAPI(`/films/${filmId}/reviews/recent`);
            renderReviews('recent-reviews-list', recent);
        } catch (error) {
            console.error("Error loading reviews:", error);
        }
    }

    function renderReviews(containerId, reviews) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        container.innerHTML = '';

        if (!reviews || reviews.length === 0) {
            container.innerHTML = '<p>No reviews yet.</p>';
            return;
        }

        reviews.forEach(r => {
            const article = document.createElement('article');
            article.className = 'review';
            
            const actualReviewId = r.id || r.review_id || r._id;
            article.dataset.reviewId = actualReviewId;

            const avatarUrl = r.profile_picture ? `http://localhost:8000/media/${r.profile_picture}` : fallbackAvatar;
            
            let stars = '';
            if (r.rating) {
                const full = Math.floor(r.rating);
                const half = r.rating % 1 !== 0;
                stars = '★'.repeat(full) + (half ? '½' : '');
            }

            let commentsHtml = '';
            if (r.comments && r.comments.length > 0) {
                commentsHtml = r.comments.map(c => `
                    <li class="comment">
                        <p><a href="profile.html?id=${c.user_id}">${c.username || 'User'}</a> ${c.text}</p>
                    </li>
                `).join('');
            }

            const isReviewLiked = r.liked_by_me || false;

            article.innerHTML = `
                <img class="avatar" src="${avatarUrl}" alt="${r.username}">
                <div class="review-body">
                    <div class="review-meta">
                        <a href="profile.html?id=${r.user_id}">${r.username || 'User'}</a>
                        <span class="stars">${stars}</span>
                    </div>
                    <p class="review-text">${r.review_text || ''}</p>
                    <div class="review-actions">
                        <button type="button" class="btn btn-orange btn-small review-like-btn" data-liked="${isReviewLiked}" style="color: ${isReviewLiked ? 'red' : ''};">${isReviewLiked ? 'Unlike' : 'Like'}</button>
                        <span class="likes"><span class="review-like-count">${r.like_count || 0}</span> likes</span>
                    </div>
                    <ul class="comments">${commentsHtml}</ul>
                    <form class="comment-form form-inline">
                        <input type="text" name="text" placeholder="Write a comment...">
                        <button type="submit" class="btn btn-small">Comment</button>
                    </form>
                </div>
            `;
            container.appendChild(article);
        });

        attachReviewEvents(container);
    }

    function attachReviewEvents(container) {
        const likeBtns = container.querySelectorAll('.review-like-btn');
        likeBtns.forEach(btn => {
            btn.addEventListener('click', async (e) => {
                e.preventDefault();
                const article = btn.closest('.review');
                const reviewId = article.dataset.reviewId;
                const countSpan = article.querySelector('.review-like-count');
                
                const currentlyLiked = btn.dataset.liked === "true";

                try {
                    if (!currentlyLiked) {
                        await fetchAPI('/likes', {
                            method: 'POST',
                            body: JSON.stringify({ target_type: 'review', target_id: reviewId })
                        });
                        btn.dataset.liked = "true";
                        btn.textContent = "Unlike";
                        btn.style.color = "red";
                        if (countSpan) countSpan.textContent = parseInt(countSpan.textContent || 0) + 1;
                    } else {
                        await fetchAPI(`/likes/review/${reviewId}`, {
                            method: 'DELETE'
                        });
                        btn.dataset.liked = "false";
                        btn.textContent = "Like";
                        btn.style.color = "";
                        if (countSpan) countSpan.textContent = Math.max(0, parseInt(countSpan.textContent || 0) - 1);
                    }
                } catch (err) {
                    console.error("Error toggling review like:", err);
                }
            });
        });

        const commentForms = container.querySelectorAll('.comment-form');
        commentForms.forEach(form => {
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                const article = form.closest('.review');
                const reviewId = article.dataset.reviewId;
                const input = form.querySelector('input[name="text"]');
                if (!input || !input.value.trim()) return;
                try {
                    await fetchAPI(`/diary-entries/${reviewId}/comments`, {
                        method: 'POST',
                        body: JSON.stringify({ text: input.value })
                    });
                    window.location.reload();
                } catch (err) {
                    console.error("Error commenting:", err);
                }
            });
        });
    }

    loadReviews();
});