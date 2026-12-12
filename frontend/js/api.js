
const API_URL = "http://localhost:8000";


async function fetchAPI(endpoint, options = {}) {
    
    const token = localStorage.getItem('token');
    
    
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };
    
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    
    const response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        headers
    });

    
    if (!response.ok) {
        if (response.status === 401) {
            
            localStorage.removeItem('token');
            window.location.href = 'login.html'; 
        }
        const error = await response.json();
        throw new Error(error.detail || 'Une erreur est survenue');
    }

    return await response.json();
}