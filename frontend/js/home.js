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

    function createFilmCard(film, reason = null) {
        let posterPath = film.poster || '';
        const posterUrl = posterPath.startsWith('http') ? posterPath : `http://localhost:8000/media/${posterPath}`;
        
        // Image de remplacement si le fichier est introuvable (404)
        const fallbackImage = "https://placehold.co/300x450/1a1c1e/FFF?text=No+Poster";

        let reasonHtml = reason ? `<p class="reason">${reason}</p>` : '';

        return `
            <li class="poster-card">
                <a href="film.html?id=${film.id}">
                    <img src="${posterUrl}" onerror="this.src='${fallbackImage}'" alt="${film.title}">
                    <p><span class="poster-title">${film.title}</span> ${film.year}</p>
                </a>
                ${reasonHtml}
            </li>
        `;
    }

    try {
        const trendingFilms = await fetchAPI('/films/trending');
        const trendingList = document.getElementById('trending-list');
        
        if (trendingFilms && trendingFilms.length > 0) {
            trendingList.innerHTML = ''; 
            trendingFilms.forEach(film => {
                trendingList.innerHTML += createFilmCard(film);
            });
        }
    } catch (error) {
        console.error("Erreur trending:", error);
    }

    try {
        const recFilms = await fetchAPI(`/users/${userId}/recommended-films`);
        const recFilmsList = document.getElementById('recommended-films-list');
        
        if (recFilms && recFilms.length > 0) {
            recFilmsList.innerHTML = '';
            recFilms.forEach(item => {
                const filmData = item.film || item; 
                const reasonText = item.reason || "Recommended for you";
                recFilmsList.innerHTML += createFilmCard(filmData, reasonText);
            });
        }
    } catch (error) {
        console.error("Erreur recommandations films:", error);
    }

    try {
        const recUsers = await fetchAPI(`/users/${userId}/recommended-users`);
        const recUsersList = document.getElementById('recommended-users-list');
        
        if (recUsers && recUsers.length > 0) {
            recUsersList.innerHTML = '';
            recUsers.forEach(user => {
                let avatarPath = user.profile_picture || '';
                const avatarUrl = avatarPath.startsWith('http') ? avatarPath : `http://localhost:8000/media/${avatarPath}`;
                
                // Image de remplacement pour les avatars
                const fallbackAvatar = "https://placehold.co/100x100/444444/FFF?text=User";
                
                recUsersList.innerHTML += `
                    <li class="user-item">
                        <img class="avatar" src="${avatarUrl}" onerror="this.src='${fallbackAvatar}'" alt="${user.username}">
                        <a class="username" href="profile.html?id=${user.user_id}">${user.username}</a>
                        <button type="button" class="btn btn-green btn-small follow-btn" data-user-id="${user.user_id}">Follow</button>
                    </li>
                `;
            });
        }
    } catch (error) {
        console.error("Erreur recommandations users:", error);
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
                console.error("Erreur recherche:", error);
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

            try {
                const results = await fetchAPI(`/films?${type}=${encodeURIComponent(name)}`);
                displaySearchResults(results, `Films of the ${type} "${name}"`);
            } catch (error) {
                console.error("Erreur browse:", error);
            }
        });
    }

    function displaySearchResults(films, titleText) {
        document.getElementById('search-results-title').textContent = titleText;
        const resultsList = document.getElementById('search-results-list');
        resultsList.innerHTML = '';

        if (films.length === 0) {
            resultsList.innerHTML = '<p style="color: white;">No films found.</p>';
            return;
        }

        films.forEach(film => {
            resultsList.innerHTML += createFilmCard(film);
        });
    }
});