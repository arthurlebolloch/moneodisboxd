document.addEventListener('DOMContentLoaded', async () => {
    const token = localStorage.getItem('token');
    const loggedUserId = localStorage.getItem('user_id');
    
    if (!token) {
        window.location.href = 'login.html';
        return;
    }

    const urlParams = new URLSearchParams(window.location.search);
    const profileId = urlParams.get('id') || loggedUserId;

    if (!profileId) {
        window.location.href = 'index.html';
        return;
    }

    const fallbackAvatar = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100'%3E%3Crect width='100%25' height='100%25' fill='%23444'/%3E%3C/svg%3E";
    const fallbackPoster = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='450'%3E%3Crect width='100%25' height='100%25' fill='%232a2a2a'/%3E%3Ctext x='50%25' y='50%25' fill='%23888' font-family='sans-serif' font-size='18' text-anchor='middle'%3ENo Poster%3C/text%3E%3C/svg%3E";

    let isFollowing = false;
    let isMe = false;

    try {
        const profile = await fetchAPI(`/users/${profileId}`);
        isMe = profile.is_me || profileId === loggedUserId;
        
        document.getElementById('profile-username').textContent = profile.username || 'Unknown';
        document.getElementById('followers-count').textContent = profile.followers_count || 0;
        document.getElementById('following-count').textContent = profile.following_count || 0;

        const avatarEl = document.getElementById('profile-picture');
        if (avatarEl) {
            if (profile.profile_picture) {
                avatarEl.src = `http://localhost:8000/media/${profile.profile_picture}`;
                avatarEl.onerror = () => { avatarEl.src = fallbackAvatar; };
            } else {
                avatarEl.src = fallbackAvatar;
            }
        }

        const followBtn = document.getElementById('profile-follow-btn');
        if (followBtn) {
            if (isMe) {
                followBtn.style.display = 'none';
            } else {
                isFollowing = profile.followed_by_me || false;
                updateFollowBtn();
                
                followBtn.addEventListener('click', async () => {
                    try {
                        if (!isFollowing) {
                            await fetchAPI('/follows', { 
                                method: 'POST', 
                                body: JSON.stringify({ followed_id: profileId }) 
                            });
                            isFollowing = true;
                            document.getElementById('followers-count').textContent = parseInt(document.getElementById('followers-count').textContent || 0) + 1;
                        } else {
                            await fetchAPI(`/follows/${profileId}`, { method: 'DELETE' });
                            isFollowing = false;
                            document.getElementById('followers-count').textContent = Math.max(0, parseInt(document.getElementById('followers-count').textContent || 0) - 1);
                        }
                        updateFollowBtn();
                    } catch (err) { 
                        console.error("Error toggling follow:", err); 
                    }
                });
            }
        }

        const favoritesList = document.getElementById('favorites-list');
        if (favoritesList) {
            if (profile.favorites && profile.favorites.length > 0) {
                favoritesList.innerHTML = profile.favorites.map(f => `
                    <li class="poster-card">
                        <a href="film.html?id=${f.film_id || f.id}">
                            <img src="http://localhost:8000/media/${f.poster || ''}" onerror="this.src='${fallbackPoster}'" alt="${f.title}">
                        </a>
                    </li>
                `).join('');
            } else {
                favoritesList.innerHTML = '<li>No favorite films yet.</li>';
            }
        }

        const diaryList = document.getElementById('diary-list');
        if (diaryList) {
            const diary = await fetchAPI(`/users/${profileId}/diary`);
            
            if (diary && diary.length > 0) {
                const diaryWithFilms = await Promise.all(diary.map(async (d) => {
                    let realFilmId = d.film_id || d.filmId || d.movie_id;
                    
                    if (!realFilmId && d.film && typeof d.film === 'object') {
                        realFilmId = d.film.film_id || d.film.id || d.film._id;
                    } else if (!realFilmId && d.film) {
                        realFilmId = d.film;
                    }

                    if (d.film && typeof d.film === 'object' && d.film.title) {
                         return { ...d, film_details: d.film, real_film_id: realFilmId };
                    }

                    if (realFilmId) {
                        try {
                            const film = await fetchAPI(`/films/${realFilmId}`);
                            return { ...d, film_details: film, real_film_id: realFilmId };
                        } catch (e) {
                            return { ...d, film_details: null, real_film_id: realFilmId };
                        }
                    }
                    return { ...d, film_details: null, real_film_id: null };
                }));

                diaryList.innerHTML = diaryWithFilms.map(d => {
                    const film = d.film_details || {};
                    const title = film.title || (d.real_film_id ? `Film #${d.real_film_id}` : 'Unknown Film');
                    const year = film.year || '';
                    const dateStr = d.watched_at ? new Date(d.watched_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
                    
                    let posterUrl = fallbackPoster;
                    if (film.poster) {
                        posterUrl = `http://localhost:8000/media/${film.poster}`;
                    }
                    
                    let starsHtml = '';
                    if (d.rating) {
                        const full = Math.floor(d.rating);
                        const half = d.rating % 1 !== 0;
                        starsHtml = `<p class="stars">${'★'.repeat(full)}${half ? '½' : ''}</p>`;
                    }

                    const entryId = d.id || d._id || d.entry_id || d.diary_id || d.review_id || d.reviewId;
                    const actionsHtml = isMe ? `
                        <div class="diary-actions">
                            <button type="button" class="btn btn-blue btn-small diary-edit-btn">Edit</button>
                            <button type="button" class="btn btn-orange btn-small diary-delete-btn" data-id="${entryId}">Delete</button>
                        </div>
                    ` : '';

                    return `
                        <article class="diary-entry" data-entry-id="${entryId}">
                            <div class="diary-date">${dateStr}</div>
                            <a class="poster-small" href="film.html?id=${d.real_film_id || ''}">
                                <img src="${posterUrl}" onerror="this.src='${fallbackPoster}'" alt="${title}">
                            </a>
                            <div class="diary-body">
                                <h3><a href="film.html?id=${d.real_film_id || ''}">${title}</a> <span class="year">${year}</span></h3>
                                ${starsHtml}
                                ${d.review_text ? `<p class="review-text">"${d.review_text}"</p>` : ''}
                            </div>
                            ${actionsHtml}
                        </article>
                    `;
                }).join('');

                if (isMe) {
                    const deleteBtns = diaryList.querySelectorAll('.diary-delete-btn');
                    deleteBtns.forEach(btn => {
                        btn.addEventListener('click', async () => {
                            const id = btn.getAttribute('data-id');
                            if (!id || id === 'undefined' || id === 'null') {
                                alert("Error: Could not find the ID of this diary entry.");
                                return;
                            }
                            if (confirm("Are you sure you want to delete this diary entry?")) {
                                try {
                                    await fetchAPI(`/diary-entries/${id}`, { method: 'DELETE' });
                                    window.location.reload();
                                } catch (err) {
                                    alert("Error deleting entry: " + err.message);
                                }
                            }
                        });
                    });
                }
            } else {
                diaryList.innerHTML = '<p>No diary entries yet.</p>';
            }
        }

        const followersList = document.getElementById('followers-list');
        if (followersList) {
            const followers = await fetchAPI(`/users/${profileId}/followers`);
            if (followers && followers.length > 0) {
                followersList.innerHTML = followers.map(u => `
                    <li class="user-item">
                        <img class="avatar" src="${u.profile_picture ? `http://localhost:8000/media/${u.profile_picture}` : fallbackAvatar}" onerror="this.src='${fallbackAvatar}'" alt="${u.username}">
                        <a class="username" href="profile.html?id=${u.user_id}">${u.username}</a>
                    </li>
                `).join('');
            } else {
                followersList.innerHTML = '<li>No followers yet.</li>';
            }
        }

        const followingList = document.getElementById('following-list');
        if (followingList) {
            const following = await fetchAPI(`/users/${profileId}/following`);
            if (following && following.length > 0) {
                followingList.innerHTML = following.map(u => `
                    <li class="user-item">
                        <img class="avatar" src="${u.profile_picture ? `http://localhost:8000/media/${u.profile_picture}` : fallbackAvatar}" onerror="this.src='${fallbackAvatar}'" alt="${u.username}">
                        <a class="username" href="profile.html?id=${u.user_id}">${u.username}</a>
                    </li>
                `).join('');
            } else {
                followingList.innerHTML = '<li>Not following anyone yet.</li>';
            }
        }

    } catch (error) {
        console.error("Error loading profile:", error);
    }

    function updateFollowBtn() {
        const followBtn = document.getElementById('profile-follow-btn');
        if (!followBtn) return;
        if (isFollowing) {
            followBtn.textContent = "Unfollow";
            followBtn.className = "btn btn-orange";
        } else {
            followBtn.textContent = "Follow";
            followBtn.className = "btn btn-green";
        }
    }
});