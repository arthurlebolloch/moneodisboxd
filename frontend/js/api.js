// Shared helpers, loaded by every page before its own script.
const API_URL = "http://localhost:8000";

const FALLBACK_POSTER = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='450'%3E%3Crect width='100%25' height='100%25' fill='%232a2a2a'/%3E%3Ctext x='50%25' y='50%25' fill='%23888' font-family='sans-serif' font-size='18' text-anchor='middle'%3ENo Poster%3C/text%3E%3C/svg%3E";
const FALLBACK_PHOTO = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='300'%3E%3Crect width='100%25' height='100%25' fill='%232a2a2a'/%3E%3Ctext x='50%25' y='50%25' fill='%23888' font-family='sans-serif' font-size='18' text-anchor='middle'%3ENo Photo%3C/text%3E%3C/svg%3E";
const FALLBACK_AVATAR = "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100'%3E%3Crect width='100%25' height='100%25' fill='%23444'/%3E%3C/svg%3E";
const FALLBACKS = { poster: FALLBACK_POSTER, photo: FALLBACK_PHOTO, avatar: FALLBACK_AVATAR };

// Images missing from media/ (posters are not versioned): any <img data-fallback="poster|photo|avatar">
// is replaced by a placeholder. One listener for the whole page (error events don't bubble, so capture).
document.addEventListener('error', (e) => {
    const img = e.target;
    if (img.tagName !== 'IMG' || !img.dataset.fallback || img.dataset.failed) return;
    img.dataset.failed = '1';
    img.src = FALLBACKS[img.dataset.fallback] || FALLBACK_POSTER;
}, true);

async function fetchAPI(endpoint, options = {}) {
    const token = localStorage.getItem('token');

    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    let response;
    try {
        response = await fetch(`${API_URL}${endpoint}`, { ...options, headers });
    } catch (e) {
        throw new Error(`Cannot reach the API (${API_URL}). Is it running?`);
    }

    // expired or invalid token: back to the login page (not for the login request itself).
    // The promise never settles, so the page shows no error message or alert while it leaves.
    if (response.status === 401 && !endpoint.startsWith('/auth/')) {
        logout();
        return new Promise(() => {});
    }

    if (!response.ok) {
        let errorMessage = `HTTP Error ${response.status}`;
        try {
            const errorData = await response.json();
            if (typeof errorData.detail === 'string') {
                errorMessage = errorData.detail;
            } else if (Array.isArray(errorData.detail)) {
                errorMessage = errorData.detail.map(e => e.msg || JSON.stringify(e)).join(' | ');
            } else if (errorData.detail) {
                errorMessage = JSON.stringify(errorData.detail);
            }
        } catch (e) { /* not JSON, keep the HTTP status */ }
        throw new Error(errorMessage);
    }

    return await response.json();
}

// ------------------------------------------------------------------ session
function saveSession(data) {
    localStorage.setItem('token', data.token);
    localStorage.setItem('user_id', data.user_id);
    localStorage.setItem('username', data.username);
}

function logout() {
    localStorage.removeItem('token');
    localStorage.removeItem('user_id');
    localStorage.removeItem('username');
    window.location.href = 'login.html';
}

// Pages other than login: redirect if not logged in, set up the nav. Returns the logged user id, or null.
function requireLogin() {
    if (!localStorage.getItem('token')) {
        window.location.href = 'login.html';
        return null;
    }
    const userId = localStorage.getItem('user_id');
    const navProfile = document.getElementById('nav-profile');
    if (navProfile && userId) navProfile.href = `profile.html?id=${encodeURIComponent(userId)}`;
    const navLogout = document.getElementById('nav-logout');
    if (navLogout) {
        navLogout.addEventListener('click', (e) => { e.preventDefault(); logout(); });
    }
    return userId;
}

// ------------------------------------------------------------------ display helpers
// Everything coming from the API is escaped before going into innerHTML (usernames, reviews, comments...).
function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

// media paths from the API are relative ("posters/603.jpg"), served by the API under /media
function mediaUrl(path, fallback = FALLBACK_POSTER) {
    return path ? `${API_URL}/media/${path}` : fallback;
}

// rating 0.5-5 -> "★★★½"
function starsText(rating) {
    if (rating === null || rating === undefined || rating === '') return '';
    const halves = Math.round(Number(rating) * 2);
    return '★'.repeat(Math.floor(halves / 2)) + (halves % 2 ? '½' : '');
}

// today as "YYYY-MM-DD" in the user's time zone (for <input type="date">)
function todayLocal() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

// "2010-03-21 00:00:00" or ISO date -> "21 Mar 2010" (dates are UTC days, so no time zone shift)
function formatDate(value) {
    if (!value) return '';
    const d = new Date(String(value).slice(0, 10) + 'T00:00:00Z');
    if (isNaN(d)) return String(value);
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}

function showMessage(container, text) {
    if (!container) return;
    const tag = ['UL', 'OL'].includes(container.tagName) ? 'li' : 'p';
    container.innerHTML = `<${tag} class="muted">${escapeHtml(text)}</${tag}>`;
}

function filmCardHtml(film, extraHtml = '') {
    const title = escapeHtml(film.title);
    return `
        <li class="poster-card">
            <a href="film.html?id=${encodeURIComponent(film.film_id)}">
                <img src="${mediaUrl(film.poster)}" data-fallback="poster" alt="${title}">
                <p><span class="poster-title">${title}</span> ${escapeHtml(film.year || '')}</p>
            </a>
            ${extraHtml}
        </li>
    `;
}

function userItemHtml(user, extraHtml = '') {
    const name = escapeHtml(user.username);
    return `
        <li class="user-item">
            <img class="avatar" src="${mediaUrl(user.profile_picture, FALLBACK_AVATAR)}" data-fallback="avatar" alt="${name}">
            <a class="username" href="profile.html?id=${encodeURIComponent(user.user_id)}">${name}</a>
            ${extraHtml}
        </li>
    `;
}
