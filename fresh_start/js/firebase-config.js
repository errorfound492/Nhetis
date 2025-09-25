// Firebase configuration
const firebaseConfig = {
    apiKey: "AIzaSyBFHiWF8OcylaPjytyagZKYFpaZ9VOuQyc",
    authDomain: "unipad-54399.firebaseapp.com",
    projectId: "unipad-54399",
    storageBucket: "unipad-54399.firebasestorage.app",
    messagingSenderId: "81593384000",
    appId: "1:81593384000:web:77da0f4db3731fa73f73a5",
    measurementId: "G-DJMFCBPRTY"
};

// Initialize Firebase
try {
    firebase.initializeApp(firebaseConfig);
    console.log('Firebase initialized successfully');
} catch (error) {
    console.error('Firebase initialization error:', error);
}

// Initialize Firestore
const db = firebase.firestore();

// Initialize Storage (only if Storage SDK is loaded)
let storage = null;
try {
    if (firebase.storage) {
        storage = firebase.storage();
        console.log('Firebase Storage initialized');
    } else {
        console.warn('Firebase Storage SDK not loaded');
    }
} catch (error) {
    console.error('Storage initialization error:', error);
}

// Enable offline persistence (optional)
db.enablePersistence({ synchronizeTabs: true })
    .then(() => {
        console.log('Firestore offline persistence enabled');
    })
    .catch((err) => {
        if (err.code === 'failed-precondition') {
            console.warn('Firestore persistence failed: Multiple tabs open');
        } else if (err.code === 'unimplemented') {
            console.warn('Firestore persistence not supported by browser');
        }
    });

// Firestore collections
const COLLECTIONS = {
    PATIENTS: 'patients',
    DOCUMENTS: 'documents',
    ANALYSES: 'medical_analyses',
    SYMPTOMS: 'symptom_assessments',
    INSURANCE: 'insurance_reports'
};

// Utility functions for Firebase operations with better error handling
const FirebaseUtils = {
    // Add patient data
    async addPatient(patientData) {
        try {
            console.log('Adding patient data:', patientData);
            
            const docRef = await db.collection(COLLECTIONS.PATIENTS).add({
                ...patientData,
                createdAt: firebase.firestore.FieldValue.serverTimestamp(),
                updatedAt: firebase.firestore.FieldValue.serverTimestamp()
            });
            
            console.log('Patient added with ID: ', docRef.id);
            return docRef.id;
        } catch (error) {
            console.error('Error adding patient: ', error);
            
            // Provide user-friendly error messages
            if (error.code === 'permission-denied') {
                throw new Error('Permission denied. Please check Firestore security rules.');
            } else if (error.code === 'unavailable') {
                throw new Error('Service unavailable. Please try again later.');
            } else {
                throw new Error(`Failed to save patient data: ${error.message}`);
            }
        }
    },

    // Get patient by ID
    async getPatient(patientId) {
        try {
            const doc = await db.collection(COLLECTIONS.PATIENTS).doc(patientId).get();
            if (doc.exists) {
                return { id: doc.id, ...doc.data() };
            } else {
                throw new Error('Patient not found');
            }
        } catch (error) {
            console.error('Error getting patient: ', error);
            throw new Error(`Failed to get patient data: ${error.message}`);
        }
    },

    // Get all patients
    async getAllPatients() {
        try {
            const snapshot = await db.collection(COLLECTIONS.PATIENTS)
                .orderBy('createdAt', 'desc')
                .get();
            
            const patients = [];
            snapshot.forEach(doc => {
                patients.push({ id: doc.id, ...doc.data() });
            });
            return patients;
        } catch (error) {
            console.error('Error getting patients: ', error);
            throw new Error(`Failed to get patients: ${error.message}`);
        }
    },

    // Upload file to storage (only if storage is available)
    async uploadFile(file, path) {
        try {
            if (!storage) {
                throw new Error('Storage not available');
            }
            
            const storageRef = storage.ref().child(path);
            const snapshot = await storageRef.put(file);
            const downloadURL = await snapshot.ref.getDownloadURL();
            return { downloadURL, path: snapshot.ref.fullPath };
        } catch (error) {
            console.error('Error uploading file: ', error);
            throw new Error(`Failed to upload file: ${error.message}`);
        }
    },

    // Updated addAnalysis method to ensure patient linking
    async addAnalysis(patientId, analysisData) {
        try {
            // Ensure patientId is included in the analysis data
            const dataWithPatientId = {
                ...analysisData,
                patientId: patientId, // Explicitly set the patient ID
                createdAt: firebase.firestore.FieldValue.serverTimestamp(),
                updatedAt: firebase.firestore.FieldValue.serverTimestamp()
            };

            console.log('Adding analysis with patient ID:', patientId);
            console.log('Analysis data:', dataWithPatientId);

            const docRef = await db.collection(COLLECTIONS.ANALYSES).add(dataWithPatientId);
            
            console.log('Analysis added with ID:', docRef.id);
            return docRef.id;
        } catch (error) {
            console.error('Error adding analysis:', error);
            throw new Error(`Failed to save analysis: ${error.message}`);
        }
    },

    // Updated getPatientAnalyses to ensure proper querying
    async getPatientAnalyses(patientId) {
        try {
            console.log('Fetching analyses for patient ID:', patientId);
            
            const snapshot = await db.collection(COLLECTIONS.ANALYSES)
                .where('patientId', '==', patientId)
                .orderBy('createdAt', 'desc')
                .get();
            
            console.log('Found', snapshot.size, 'analyses for patient');
            
            const analyses = [];
            snapshot.forEach(doc => {
                const data = doc.data();
                console.log('Analysis found:', doc.id, data);
                analyses.push({ 
                    id: doc.id, 
                    ...data 
                });
            });
            
            return analyses;
        } catch (error) {
            console.error('Error getting analyses:', error);
            
            // If the error is due to missing index, try without orderBy
            if (error.code === 'failed-precondition') {
                console.log('Retrying without orderBy...');
                try {
                    const snapshot = await db.collection(COLLECTIONS.ANALYSES)
                        .where('patientId', '==', patientId)
                        .get();
                    
                    const analyses = [];
                    snapshot.forEach(doc => {
                        analyses.push({ id: doc.id, ...doc.data() });
                    });
                    
                    // Sort manually by createdAt
                    analyses.sort((a, b) => {
                        const dateA = a.createdAt?.toDate() || new Date(0);
                        const dateB = b.createdAt?.toDate() || new Date(0);
                        return dateB - dateA;
                    });
                    
                    return analyses;
                } catch (retryError) {
                    console.error('Retry failed:', retryError);
                    throw new Error(`Failed to get analyses: ${retryError.message}`);
                }
            }
            
            throw new Error(`Failed to get analyses: ${error.message}`);
        }
    },

    // Add method to get all analyses (for debugging)
    async getAllAnalyses() {
        try {
            const snapshot = await db.collection(COLLECTIONS.ANALYSES).get();
            const analyses = [];
            snapshot.forEach(doc => {
                analyses.push({ id: doc.id, ...doc.data() });
            });
            console.log('All analyses in database:', analyses);
            return analyses;
        } catch (error) {
            console.error('Error getting all analyses:', error);
            return [];
        }
    },

    // Add symptom assessment
    async addSymptomAssessment(patientId, assessmentData) {
        try {
            const docRef = await db.collection(COLLECTIONS.SYMPTOMS).add({
                patientId,
                ...assessmentData,
                createdAt: firebase.firestore.FieldValue.serverTimestamp()
            });
            return docRef.id;
        } catch (error) {
            console.error('Error adding symptom assessment: ', error);
            throw new Error(`Failed to save symptom assessment: ${error.message}`);
        }
    },

    // Add insurance report
    async addInsuranceReport(patientId, reportData) {
        try {
            const docRef = await db.collection(COLLECTIONS.INSURANCE).add({
                patientId,
                ...reportData,
                createdAt: firebase.firestore.FieldValue.serverTimestamp()
            });
            return docRef.id;
        } catch (error) {
            console.error('Error adding insurance report: ', error);
            throw new Error(`Failed to save insurance report: ${error.message}`);
        }
    },

    // Test connection
    async testConnection() {
        try {
            const testDoc = await db.collection('test').add({
                test: true,
                timestamp: firebase.firestore.FieldValue.serverTimestamp()
            });
            
            // Clean up
            await db.collection('test').doc(testDoc.id).delete();
            
            return true;
        } catch (error) {
            console.error('Firebase connection test failed:', error);
            return false;
        }
    }
};

// Export for use in other files
window.FirebaseUtils = FirebaseUtils;
window.COLLECTIONS = COLLECTIONS;
window.db = db;
window.storage = storage;

console.log('Firebase config loaded successfully');