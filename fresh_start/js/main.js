// Main utility functions and error handling

// Global error handler for Firebase
window.addEventListener('unhandledrejection', function(event) {
    console.error('Unhandled promise rejection:', event.reason);
    
    if (event.reason && event.reason.code) {
        let userMessage = '';
        
        switch (event.reason.code) {
            case 'permission-denied':
                userMessage = 'Permission denied. Please contact administrator.';
                break;
            case 'unavailable':
                userMessage = 'Service temporarily unavailable. Please try again.';
                break;
            case 'network-request-failed':
                userMessage = 'Network error. Please check your internet connection.';
                break;
            default:
                userMessage = 'An error occurred. Please try again.';
        }
        
        showNotification(userMessage, 'error');
    }
});

// Notification system
function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 1rem 1.5rem;
        background: ${type === 'error' ? '#ef4444' : type === 'success' ? '#10b981' : '#3b82f6'};
        color: white;
        border-radius: 8px;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
        z-index: 10000;
        max-width: 400px;
        opacity: 0;
        transform: translateX(100%);
        transition: all 0.3s ease;
    `;
    
    notification.innerHTML = `
        <div style="display: flex; align-items: center; gap: 0.5rem;">
            <i class="fas fa-${type === 'error' ? 'exclamation-circle' : type === 'success' ? 'check-circle' : 'info-circle'}"></i>
            <span>${message}</span>
        </div>
    `;
    
    document.body.appendChild(notification);
    
    // Animate in
    setTimeout(() => {
        notification.style.opacity = '1';
        notification.style.transform = 'translateX(0)';
    }, 100);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        notification.style.opacity = '0';
        notification.style.transform = 'translateX(100%)';
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 300);
    }, 5000);
}

// Test Firebase connection
async function testFirebaseConnection() {
    try {
        console.log('Testing Firebase connection...');
        
        if (typeof FirebaseUtils === 'undefined') {
            console.log('FirebaseUtils not loaded yet');
            return false;
        }
        
        // Test Firestore
        const testDoc = await db.collection('test').add({
            test: true,
            timestamp: firebase.firestore.FieldValue.serverTimestamp()
        });
        
        console.log('Firebase connection successful!');
        
        // Clean up test document
        await db.collection('test').doc(testDoc.id).delete();
        
        return true;
    } catch (error) {
        console.error('Firebase connection failed:', error);
        showNotification('Firebase connection failed: ' + error.message, 'error');
        return false;
    }
}

// Utility functions
const Utils = {
    // Format date
    formatDate(date) {
        if (!date) return '';
        const d = new Date(date);
        return d.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'long',
            day: 'numeric'
        });
    },
    
    // Calculate age from date of birth
    calculateAge(dateOfBirth) {
        if (!dateOfBirth) return '';
        const today = new Date();
        const birthDate = new Date(dateOfBirth);
        let age = today.getFullYear() - birthDate.getFullYear();
        const monthDiff = today.getMonth() - birthDate.getMonth();
        
        if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < birthDate.getDate())) {
            age--;
        }
        
        return age;
    },
    
    // Generate unique ID
    generateId() {
        return Date.now().toString(36) + Math.random().toString(36).substr(2);
    },
    
    // Sanitize text
    sanitizeText(text) {
        if (!text) return '';
        return text.trim().replace(/[<>]/g, '');
    }
};

// Export for global use
window.Utils = Utils;
window.showNotification = showNotification;
window.testFirebaseConnection = testFirebaseConnection;

console.log('Main.js loaded successfully');