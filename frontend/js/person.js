document.addEventListener('DOMContentLoaded', async () => {
    const token = localStorage.getItem('token');
    if (!token) {
        window.location.href = 'login.html';
        return;
    }

    const urlParams = new URLSearchParams(window.location.search);
    const personId = urlParams.get('id');

    if (!personId) {
        window.location.href = 'index.html';
        return;
    }

    try {
        const person = await fetchAPI(`/people/${personId}`);
        
        const nameEl = document.getElementById('person-name') || document.querySelector('h1');
        if (nameEl) nameEl.textContent = person.name || 'Unknown';

        const bioEl = document.getElementById('person-bio') || document.getElementById('bio') || document.getElementById('person-biography');
        if (bioEl) bioEl.textContent = person.biography || 'No biography available.';

        const birthEl = document.getElementById('person-birth') || document.getElementById('birth-date') || document.getElementById('birth');
        if (birthEl) birthEl.textContent = person.birth_date ? `Born on ${person.birth_date.split(' ')[0]}` : '';

        const photoEl = document.getElementById('person-photo') || document.querySelector('.profile-picture') || document.querySelector('.page-header-poster');
        if (photoEl && person.photo) {
            photoEl.src = `http://localhost:8000/media/${person.photo}`;
            photoEl.onerror = () => { 
                photoEl.src = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='300'%3E%3Crect width='100%25' height='100%25' fill='%232a2a2a'/%3E%3Ctext x='50%25' y='50%25' fill='%23888' font-family='sans-serif' font-size='18' text-anchor='middle'%3ENo Photo%3C/text%3E%3C/svg%3E"; 
            };
        }

        const castList = document.getElementById('acted-in-list') || document.getElementById('acted-list');
        if (castList) {
            if (person.acted_in && person.acted_in.length > 0) {
                castList.innerHTML = person.acted_in.map(f => `
                    <li class="poster-card">
                        <a href="film.html?id=${f.film_id}">
                            <p><span class="poster-title">${f.title}</span> ${f.year}</p>
                            <p class="muted">${f.character ? 'as ' + f.character : ''}</p>
                        </a>
                    </li>
                `).join('');
            } else {
                castList.innerHTML = '<li>No acting roles.</li>';
            }
        }

        const crewList = document.getElementById('worked-on-list') || document.getElementById('worked-list');
        if (crewList) {
            if (person.worked_on && person.worked_on.length > 0) {
                crewList.innerHTML = person.worked_on.map(f => `
                    <li class="poster-card">
                        <a href="film.html?id=${f.film_id}">
                            <p><span class="poster-title">${f.title}</span> ${f.year}</p>
                            <p class="muted">${f.role || ''}</p>
                        </a>
                    </li>
                `).join('');
            } else {
                crewList.innerHTML = '<li>No crew roles.</li>';
            }
        }

    } catch (error) {
        console.error("Error loading person:", error);
    }
});