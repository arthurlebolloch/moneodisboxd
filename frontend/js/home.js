document.addEventListener('DOMContentLoaded', async () => {
    const token = localStorage.getItem('token');
    const userId = localStorage.getItem('user_id');
    
    if (!token) {
        window.location.href = 'login.html';
        return;
    }

    const navProfile = document.getElementById('nav-profile');
    if (navProfile && userId) {
        navProfile.href = `profile.html?id=${userId}`;
    }

    const fallbackPoster = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='450'%3E%3Crect width='100%25' height='100%25' fill='%232a2a2a'/%3E%3Ctext x='50%25' y='50%25' fill='%23888' font-family='sans-serif' font-size='18' text-anchor='middle'%3ENo Poster%3C/text%3E%3C/svg%3E";
    const fallbackAvatar = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100'%3E%3Crect width='100%25' height='100%25' fill='%23444'/%3E%3C/svg%3E";

    function createFilmCard(film, reason = null) {
        const posterUrl = film.poster ? `http://localhost:8000/media/${film.poster}` : fallbackPoster;
        const reasonHtml = reason ? `<p class="reason">${reason}</p>` : '';

        return `
            <li class="poster-card">
                <a href="film.html?id=${film.film_id || film.id}">
                    <img src="${posterUrl}" onerror="this.src='${fallbackPoster}'" alt="${film.title}">
                    <p><span class="poster-title">${film.title}</span> ${film.year || ''}</p>
                </a>
                ${reasonHtml}
            </li>
        `;
    }

    try {
        const trendingFilms = await fetchAPI('/films/trending');
        const trendingList = document.getElementById('trending-list');
        if (trendingFilms && trendingFilms.length > 0 && trendingList) {
            trendingList.innerHTML = trendingFilms.map(film => createFilmCard(film)).join('');
        }
    } catch (error) {
        console.error("Error trending:", error);
    }

    try {
        const recFilms = await fetchAPI(`/users/${userId}/recommended-films`);
        const recFilmsList = document.getElementById('recommended-films-list');
        if (recFilms && recFilms.length > 0 && recFilmsList) {
            recFilmsList.innerHTML = recFilms.map(item => {
                const filmData = item.film || item; 
                const reasonText = item.reason || "Recommended for you";
                return createFilmCard(filmData, reasonText);
            }).join('');
        }
    } catch (error) {
        console.error("Error recommended films:", error);
    }

    try {
        const recUsers = await fetchAPI(`/users/${userId}/recommended-users`);
        const recUsersList = document.getElementById('recommended-users-list');
        
        if (recUsers && recUsers.length > 0 && recUsersList) {
            recUsersList.innerHTML = recUsers.map(user => {
                const avatarUrl = user.profile_picture ? `http://localhost:8000/media/${user.profile_picture}` : fallbackAvatar;
                return `
                    <li class="user-item">
                        <img class="avatar" src="${avatarUrl}" onerror="this.src='${fallbackAvatar}'" alt="${user.username}">
                        <a class="username" href="profile.html?id=${user.user_id}">${user.username}</a>
                        <button type="button" class="btn btn-green btn-small follow-btn" data-user-id="${user.user_id}">Follow</button>
                    </li>
                `;
            }).join('');

            attachFollowEvents(recUsersList);
        }
    } catch (error) {
        console.error("Error recommended users:", error);
    }

    function attachFollowEvents(container) {
        const followBtns = container.querySelectorAll('.follow-btn');
        followBtns.forEach(btn => {
            btn.addEventListener('click', async () => {
                const targetUserId = btn.dataset.userId;
                try {
                    await fetchAPI('/follows', {
                        method: 'POST',
                        body: JSON.stringify({ followed_id: targetUserId })
                    });
                    btn.textContent = "Following";
                    btn.className = "btn btn-orange btn-small follow-btn";
                    btn.disabled = true;
                } catch (error) {
                    console.error("Error following:", error);
                }
            });
        });
    }

    async function fetchAndDisplayBrowseResults(type, name) {
        try {
            const results = await fetchAPI(`/films?${type}=${encodeURIComponent(name)}`);
            displaySearchResults(results, `Films of the ${type} "${name}"`);
            const resultsSection = document.getElementById('search-results');
            if (resultsSection) {
                resultsSection.scrollIntoView({ behavior: 'smooth' });
            }
        } catch (error) {
            console.error("Browse error:", error);
        }
    }

    const searchForm = document.getElementById('search-form');
    if (searchForm) {
        searchForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const searchTitle = document.getElementById('search-title').value.trim();
            if (!searchTitle) return;

            try {
                const results = await fetchAPI(`/films?search=${encodeURIComponent(searchTitle)}`);
                displaySearchResults(results, `Results for "${searchTitle}"`);
            } catch (error) {
                console.error("Search error:", error);
            }
        });
    }

    const browseForm = document.getElementById('browse-form');
    if (browseForm) {
        browseForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const type = document.getElementById('browse-type').value;
            const name = document.getElementById('browse-name').value.trim();
            if (!name) return;
            fetchAndDisplayBrowseResults(type, name);
        });
    }

    function displaySearchResults(films, titleText) {
        const resultsSection = document.getElementById('search-results');
        const resultsTitle = document.getElementById('search-results-title');
        const resultsList = document.getElementById('search-results-list');
        
        if (!resultsSection || !resultsList) return;

        resultsSection.style.display = 'block';
        resultsTitle.textContent = titleText;

        if (films.length === 0) {
            resultsList.innerHTML = '<p style="color: white;">No films found.</p>';
            return;
        }

        resultsList.innerHTML = films.map(film => createFilmCard(film)).join('');
    }

    const urlParams = new URLSearchParams(window.location.search);
    const genreParam = urlParams.get('genre');
    const themeParam = urlParams.get('theme');

    if (genreParam) {
        document.getElementById('browse-type').value = 'genre';
        document.getElementById('browse-name').value = genreParam;
        fetchAndDisplayBrowseResults('genre', genreParam);
    } else if (themeParam) {
        document.getElementById('browse-type').value = 'theme';
        document.getElementById('browse-name').value = themeParam;
        fetchAndDisplayBrowseResults('theme', themeParam);
    }
});