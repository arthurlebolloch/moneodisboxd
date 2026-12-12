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
        let errorMessage = 'An error occurred';
        try {
            const errorData = await response.json();
            if (errorData.detail) {
                if (typeof errorData.detail === 'string') {
                    errorMessage = errorData.detail;
                } else if (Array.isArray(errorData.detail)) {
                    errorMessage = errorData.detail.map(e => e.msg || JSON.stringify(e)).join(' | ');
                } else {
                    errorMessage = JSON.stringify(errorData.detail);
                }
            }
        } catch (e) {
            errorMessage = `HTTP Error ${response.status}`;
        }
        throw new Error(errorMessage);
    }

    return await response.json();
}