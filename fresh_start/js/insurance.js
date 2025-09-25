class InsuranceCalculator {
    constructor() {
        this.currentPatient = null;
        this.uploadedDocuments = [];
        this.initializeEventListeners();
        this.loadPatients();
    }

    initializeEventListeners() {
        // Patient selector
        document.getElementById('insurancePatientSelector').addEventListener('change', (e) => {
            if (e.target.value) {
                this.selectPatient(e.target.value);
            }
        });

        // Calculate button
        document.getElementById('calculateCoverageBtn').addEventListener('click', () => {
            this.calculateCoverage();
        });

        // File upload
        const fileUploadArea = document.getElementById('insuranceFileUploadArea');
        const fileInput = document.getElementById('insuranceFileInput');

        fileUploadArea.addEventListener('click', () => fileInput.click());
        fileUploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            fileUploadArea.classList.add('drag-over');
        });
        fileUploadArea.addEventListener('dragleave', () => {
            fileUploadArea.classList.remove('drag-over');
        });
        fileUploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            fileUploadArea.classList.remove('drag-over');
            this.handleFileUpload(Array.from(e.dataTransfer.files));
        });
        fileInput.addEventListener('change', (e) => {
            this.handleFileUpload(Array.from(e.target.files));
        });
    }

    async loadPatients() {
        try {
            const patients = await FirebaseUtils.getAllPatients();
            this.populatePatientSelector(patients);
        } catch (error) {
            console.error('Error loading patients:', error);
            showNotification('Error loading patients', 'error');
        }
    }

    populatePatientSelector(patients) {
        const selector = document.getElementById('insurancePatientSelector');
        selector.innerHTML = '<option value="">Select a patient...</option>';
        
        patients.forEach(patient => {
            const option = document.createElement('option');
            option.value = patient.id;
            option.textContent = `${patient.personalInfo.firstName} ${patient.personalInfo.lastName}`;
            selector.appendChild(option);
        });
    }

    async selectPatient(patientId) {
        try {
            const patient = await FirebaseUtils.getPatient(patientId);
            this.currentPatient = patient;
            console.log('Selected patient:', patient);
        } catch (error) {
            console.error('Error selecting patient:', error);
            showNotification('Error loading patient data', 'error');
        }
    }

    async handleFileUpload(files) {
        const container = document.getElementById('insuranceUploadedFiles');
        
        files.forEach(file => {
            const fileItem = document.createElement('div');
            fileItem.className = 'uploaded-file-item';
            fileItem.style.cssText = `
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 0.75rem;
                margin: 0.5rem 0;
                background: var(--bg-secondary);
                border-radius: 4px;
                border: 1px solid var(--border-color);
            `;

            fileItem.innerHTML = `
                <div>
                    <i class="fas fa-file"></i>
                    <span style="margin-left: 0.5rem;">${file.name}</span>
                    <small style="color: var(--text-secondary); margin-left: 0.5rem;">
                        (${(file.size / 1024 / 1024).toFixed(2)} MB)
                    </small>
                </div>
                <button class="btn btn-sm" onclick="this.parentElement.remove()">
                    <i class="fas fa-times"></i>
                </button>
            `;

            container.appendChild(fileItem);
            this.uploadedDocuments.push(file);
        });
    }

    async calculateCoverage() {
        try {
            if (!this.currentPatient) {
                showNotification('Please select a patient first', 'error');
                return;
            }

            // Collect form data
            const formData = this.collectFormData();
            
            // Validate required fields
            this.validateFormData(formData);

            // Calculate coverage
            const coverageResult = this.performCoverageCalculation(formData);

            // Save to database
            await this.saveCoverageReport(coverageResult);

            // Display results
            this.displayCoverageResults(coverageResult);

            showNotification('Coverage calculated successfully!', 'success');

        } catch (error) {
            console.error('Error calculating coverage:', error);
            showNotification(error.message, 'error');
        }
    }

    collectFormData() {
        return {
            insurance: {
                provider: document.getElementById('insuranceProvider').value,
                policyNumber: document.getElementById('policyNumber').value,
                planType: document.getElementById('planType').value,
                deductible: parseFloat(document.getElementById('deductible').value) || 0,
                copayAmount: parseFloat(document.getElementById('copayAmount').value) || 0,
                coinsurancePercent: parseFloat(document.getElementById('coinsurancePercent').value) || 0
            },
            treatment: {
                type: document.getElementById('treatmentType').value,
                cost: parseFloat(document.getElementById('treatmentCost').value),
                providerNetwork: document.getElementById('providerNetwork').value,
                date: document.getElementById('treatmentDate').value,
                description: document.getElementById('treatmentDescription').value
            }
        };
    }

    validateFormData(formData) {
        const required = [
            { field: formData.insurance.provider, name: 'Insurance Provider' },
            { field: formData.insurance.policyNumber, name: 'Policy Number' },
            { field: formData.insurance.planType, name: 'Plan Type' },
            { field: formData.treatment.type, name: 'Treatment Type' },
            { field: formData.treatment.cost, name: 'Treatment Cost' }
        ];

        for (const item of required) {
            if (!item.field) {
                throw new Error(`${item.name} is required`);
            }
        }

        if (formData.treatment.cost <= 0) {
            throw new Error('Treatment cost must be greater than 0');
        }
    }

    performCoverageCalculation(formData) {
        const { insurance, treatment } = formData;
        const treatmentCost = treatment.cost;

        // Base coverage calculation
        let coveragePercentage = this.getCoveragePercentage(insurance.planType, treatment.providerNetwork);
        
        // Apply deductible
        let remainingCost = treatmentCost;
        let deductibleApplied = 0;
        
        if (insurance.deductible > 0) {
            deductibleApplied = Math.min(treatmentCost, insurance.deductible);
            remainingCost = Math.max(0, treatmentCost - insurance.deductible);
        }

        // Apply copay (for certain visit types)
        let copayApplied = 0;
        if (this.isCopayApplicable(treatment.type)) {
            copayApplied = insurance.copayAmount;
            remainingCost = Math.max(0, remainingCost - copayApplied);
        }

        // Apply coinsurance
        let coinsuranceAmount = 0;
        if (insurance.coinsurancePercent > 0 && remainingCost > 0) {
            coinsuranceAmount = remainingCost * (insurance.coinsurancePercent / 100);
            remainingCost = remainingCost - coinsuranceAmount;
        }

        // Calculate final amounts
        const insurancePays = remainingCost;
        const patientPays = deductibleApplied + copayApplied + coinsuranceAmount;
        const totalCovered = (insurancePays / treatmentCost) * 100;

        return {
            patientId: this.currentPatient.id,
            insurance: formData.insurance,
            treatment: formData.treatment,
            calculation: {
                totalCost: treatmentCost,
                deductibleApplied,
                copayApplied,
                coinsuranceAmount,
                insurancePays,
                patientPays,
                coveragePercentage: totalCovered,
                networkStatus: treatment.providerNetwork
            },
            breakdown: this.generateBreakdown(formData, {
                totalCost: treatmentCost,
                deductibleApplied,
                copayApplied,
                coinsuranceAmount,
                insurancePays,
                patientPays
            }),
            calculatedAt: new Date().toISOString()
        };
    }

    getCoveragePercentage(planType, networkStatus) {
        const coverageRates = {
            'hmo': { 'in-network': 0.9, 'out-network': 0.0 },
            'ppo': { 'in-network': 0.8, 'out-network': 0.6 },
            'epo': { 'in-network': 0.85, 'out-network': 0.0 },
            'pos': { 'in-network': 0.85, 'out-network': 0.5 },
            'hdhp': { 'in-network': 0.8, 'out-network': 0.6 }
        };

        return coverageRates[planType]?.[networkStatus] || 0.7;
    }

    isCopayApplicable(treatmentType) {
        const copayTreatments = ['consultation', 'specialist', 'therapy'];
        return copayTreatments.includes(treatmentType);
    }

    generateBreakdown(formData, amounts) {
        return [
            `Total treatment cost: $${amounts.totalCost.toFixed(2)}`,
            `Deductible applied: $${amounts.deductibleApplied.toFixed(2)}`,
            amounts.copayApplied > 0 ? `Copay: $${amounts.copayApplied.toFixed(2)}` : null,
            amounts.coinsuranceAmount > 0 ? `Coinsurance (${formData.insurance.coinsurancePercent}%): $${amounts.coinsuranceAmount.toFixed(2)}` : null,
            `Insurance pays: $${amounts.insurancePays.toFixed(2)}`,
            `Patient responsibility: $${amounts.patientPays.toFixed(2)}`
        ].filter(Boolean);
    }

    async saveCoverageReport(coverageResult) {
        try {
            await FirebaseUtils.addInsuranceReport(this.currentPatient.id, coverageResult);
        } catch (error) {
            console.error('Error saving coverage report:', error);
            throw new Error('Failed to save coverage report');
        }
    }

    displayCoverageResults(result) {
        const resultsContainer = document.getElementById('coverageResults');
        const contentContainer = document.getElementById('coverageContent');

        contentContainer.innerHTML = `
            <div class="coverage-summary">
                <div class="coverage-breakdown">
                    <div class="coverage-item">
                        <span class="amount">$${result.calculation.totalCost.toFixed(2)}</span>
                        <span class="label">Total Cost</span>
                    </div>
                    <div class="coverage-item">
                        <span class="amount">$${result.calculation.insurancePays.toFixed(2)}</span>
                        <span class="label">Insurance Pays</span>
                    </div>
                    <div class="coverage-item">
                        <span class="amount">$${result.calculation.patientPays.toFixed(2)}</span>
                        <span class="label">You Pay</span>
                    </div>
                    <div class="coverage-item">
                        <span class="amount">${result.calculation.coveragePercentage.toFixed(1)}%</span>
                        <span class="label">Coverage</span>
                    </div>
                </div>

                <div class="detailed-breakdown">
                    <h4>Detailed Breakdown</h4>
                    <div class="breakdown-table">
                        ${result.breakdown.map(item => `
                            <div class="breakdown-row">${item}</div>
                        `).join('')}
                    </div>
                </div>

                <div class="coverage-notes">
                    <h4>Important Notes</h4>
                    <ul>
                        <li>This calculation is an estimate based on the information provided</li>
                        <li>Actual coverage may vary based on your specific policy terms</li>
                        <li>Contact your insurance provider for exact coverage details</li>
                        <li>Pre-authorization may be required for certain treatments</li>
                    </ul>
                </div>

                <div class="export-options" style="margin-top: 2rem;">
                    <button class="btn btn-primary" onclick="insuranceCalculator.exportReport()">
                        <i class="fas fa-download"></i>
                        Export Report
                    </button>
                    <button class="btn btn-secondary" onclick="insuranceCalculator.resetForm()">
                        <i class="fas fa-refresh"></i>
                        Calculate Another
                    </button>
                </div>
            </div>
        `;

        resultsContainer.classList.remove('hidden');
        resultsContainer.scrollIntoView({ behavior: 'smooth' });
    }

    exportReport() {
        // Simple text export - in real app, generate PDF
        showNotification('Export feature coming soon!', 'info');
    }

    resetForm() {
        document.getElementById('insuranceForm').reset();
        document.getElementById('insuranceUploadedFiles').innerHTML = '';
        document.getElementById('coverageResults').classList.add('hidden');
        this.uploadedDocuments = [];
    }
}

// Initialize when page loads
let insuranceCalculator;
document.addEventListener('DOMContentLoaded', () => {
    insuranceCalculator = new InsuranceCalculator();
});