class HistoryManager {
    constructor() {
        this.currentPatient = null;
        this.analyses = [];
        this.initializeEventListeners();
        this.loadAllPatients();
    }

    initializeEventListeners() {
        const patientSelector = document.getElementById('patientSelector');
        patientSelector.addEventListener('change', (e) => {
            if (e.target.value) {
                this.loadPatientHistory(e.target.value);
            } else {
                this.hidePatientInfo();
            }
        });
    }

    async loadAllPatients() {
        try {
            this.showLoading(true);
            const patients = await FirebaseUtils.getAllPatients();
            this.populatePatientSelector(patients);
            
            // If there's a current patient in localStorage, select it
            const currentPatientId = localStorage.getItem('currentPatientId');
            if (currentPatientId && patients.find(p => p.id === currentPatientId)) {
                document.getElementById('patientSelector').value = currentPatientId;
                this.loadPatientHistory(currentPatientId);
            }
        } catch (error) {
            console.error('Error loading patients:', error);
            showNotification('Error loading patients: ' + error.message, 'error');
        } finally {
            this.showLoading(false);
        }
    }

    populatePatientSelector(patients) {
        const selector = document.getElementById('patientSelector');
        selector.innerHTML = '<option value="">Select a patient...</option>';
        
        patients.forEach(patient => {
            const option = document.createElement('option');
            option.value = patient.id;
            option.textContent = `${patient.personalInfo.firstName} ${patient.personalInfo.lastName} - ${Utils.calculateAge(patient.personalInfo.dateOfBirth)} years`;
            selector.appendChild(option);
        });
    }

    async loadPatientHistory(patientId) {
        try {
            this.showLoading(true);
            
            console.log('Loading history for patient ID:', patientId);
            
            // Load patient info
            const patient = await FirebaseUtils.getPatient(patientId);
            this.currentPatient = patient;
            console.log('Patient loaded:', patient);
            
            // Load medical analyses
            const analyses = await FirebaseUtils.getPatientAnalyses(patientId);
            this.analyses = analyses;
            console.log('Analyses loaded:', analyses);
            
            // Debug: Also check all analyses in database
            const allAnalyses = await FirebaseUtils.getAllAnalyses();
            console.log('All analyses in database:', allAnalyses);
            
            this.displayPatientInfo(patient);
            this.displayMedicalAnalyses(analyses);
            this.displayHealthTimeline(analyses);
            this.showPatientInfo();
            
            // Store in localStorage for future use
            localStorage.setItem('currentPatientId', patientId);
            
        } catch (error) {
            console.error('Error loading patient history:', error);
            showNotification('Error loading patient history: ' + error.message, 'error');
        } finally {
            this.showLoading(false);
        }
    }

    displayPatientInfo(patient) {
        const container = document.getElementById('patientInfo');
        const age = Utils.calculateAge(patient.personalInfo.dateOfBirth);
        
        container.innerHTML = `
            <div class="patient-info-item">
                <strong>Name:</strong>
                <span>${patient.personalInfo.firstName} ${patient.personalInfo.lastName}</span>
            </div>
            <div class="patient-info-item">
                <strong>Age:</strong>
                <span>${age} years</span>
            </div>
            <div class="patient-info-item">
                <strong>Gender:</strong>
                <span>${patient.personalInfo.gender}</span>
            </div>
            <div class="patient-info-item">
                <strong>Blood Group:</strong>
                <span>${patient.medicalInfo.bloodGroup || 'Not specified'}</span>
            </div>
            <div class="patient-info-item">
                <strong>Email:</strong>
                <span>${patient.contactInfo.email}</span>
            </div>
            <div class="patient-info-item">
                <strong>Phone:</strong>
                <span>${patient.contactInfo.phone}</span>
            </div>
            ${patient.medicalInfo.allergies ? `
            <div class="patient-info-item" style="grid-column: 1 / -1;">
                <strong>Allergies:</strong>
                <span>${patient.medicalInfo.allergies}</span>
            </div>
            ` : ''}
            ${patient.medicalInfo.medicalConditions ? `
            <div class="patient-info-item" style="grid-column: 1 / -1;">
                <strong>Medical Conditions:</strong>
                <span>${patient.medicalInfo.medicalConditions}</span>
            </div>
            ` : ''}
        `;
    }

    displayMedicalAnalyses(analyses) {
        const container = document.getElementById('medicalAnalyses');
        
        if (analyses.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-file-medical" style="font-size: 3rem; color: var(--text-secondary); margin-bottom: 1rem;"></i>
                    <p>No medical analyses available</p>
                </div>
            `;
            return;
        }

        container.innerHTML = analyses.map(analysis => `
            <div class="analysis-card">
                <div class="analysis-header">
                    <div class="analysis-title">
                        <i class="fas fa-file-medical-alt text-primary"></i>
                        <span>${analysis.fileName || 'Medical Document'}</span>
                        <span class="analysis-date">${Utils.formatDate(analysis.createdAt?.toDate())}</span>
                    </div>
                    <div class="document-type-badge">
                        ${analysis.documentType || 'Medical Document'}
                    </div>
                </div>
                
                <div class="analysis-summary">
                    <h4>Summary</h4>
                    <p>${analysis.summary || analysis.analysis?.summary || 'No summary available'}</p>
                </div>
                
                ${analysis.findings || analysis.analysis?.findings ? `
                <div class="analysis-findings">
                    <h4>Key Findings</h4>
                    <ul>
                        ${(analysis.findings || analysis.analysis?.findings || []).map(finding => `
                            <li>${finding}</li>
                        `).join('')}
                    </ul>
                </div>
                ` : ''}
                
                ${analysis.recommendations || analysis.analysis?.recommendations ? `
                <div class="analysis-recommendations">
                    <h4>Recommendations</h4>
                    <ul>
                        ${(analysis.recommendations || analysis.analysis?.recommendations || []).map(rec => `
                            <li>${rec}</li>
                        `).join('')}
                    </ul>
                </div>
                ` : ''}
                
                <details class="extracted-text-details">
                    <summary>View Extracted Text</summary>
                    <div class="extracted-text">
                        <pre>${analysis.extractedText || 'No text extracted'}</pre>
                    </div>
                </details>
            </div>
        `).join('');
    }

    displayHealthTimeline(analyses) {
        const container = document.getElementById('healthTimeline');
        
        if (analyses.length === 0) {
            container.innerHTML = '<p class="text-center text-secondary">No timeline data available</p>';
            return;
        }

        // Sort analyses by date
        const sortedAnalyses = [...analyses].sort((a, b) => {
            const dateA = a.createdAt?.toDate() || new Date();
            const dateB = b.createdAt?.toDate() || new Date();
            return dateB - dateA;
        });

        container.innerHTML = `
            <div class="timeline">
                ${sortedAnalyses.map((analysis, index) => `
                    <div class="timeline-item">
                        <div class="timeline-marker"></div>
                        <div class="timeline-content">
                            <div class="timeline-date">
                                ${Utils.formatDate(analysis.createdAt?.toDate())}
                            </div>
                            <div class="timeline-title">
                                ${analysis.documentType || 'Medical Document'}
                            </div>
                            <div class="timeline-summary">
                                ${analysis.summary || analysis.analysis?.summary || 'Document processed'}
                            </div>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    showPatientInfo() {
        document.getElementById('patientInfoSection').classList.remove('hidden');
        document.getElementById('noDataSection').classList.add('hidden');
    }

    hidePatientInfo() {
        document.getElementById('patientInfoSection').classList.add('hidden');
        document.getElementById('noDataSection').classList.remove('hidden');
    }

    showLoading(show) {
        const overlay = document.getElementById('loadingOverlay');
        if (show) {
            overlay.classList.remove('hidden');
        } else {
            overlay.classList.add('hidden');
        }
    }
}

// Global function for refresh button
function loadAllPatients() {
    if (window.historyManager) {
        window.historyManager.loadAllPatients();
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    window.historyManager = new HistoryManager();
});