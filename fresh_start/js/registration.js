class PatientRegistration {
    constructor() {
        this.uploadedDocuments = [];
        this.currentStep = 1;
        this.initializeEventListeners();
        this.initializeFileUpload();
    }

    initializeEventListeners() {
        document.getElementById('registrationForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleRegistration();
        });

        // Step navigation
        document.querySelectorAll('.step-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const step = parseInt(e.target.dataset.step);
                this.goToStep(step);
            });
        });
    }

    initializeFileUpload() {
        const fileUploadArea = document.getElementById('documentUploadArea');
        const fileInput = document.getElementById('documentFiles');

        if (!fileUploadArea || !fileInput) return;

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

    async handleFileUpload(files) {
        const allowedTypes = ['application/pdf', 'image/jpeg', 'image/png', 'image/jpg'];
        const maxSize = 10 * 1024 * 1024; // 10MB
        
        for (const file of files) {
            if (!allowedTypes.includes(file.type)) {
                showNotification(`File ${file.name} is not supported. Please upload PDF, JPG, or PNG files.`, 'error');
                continue;
            }
            
            if (file.size > maxSize) {
                showNotification(`File ${file.name} is too large. Maximum size is 10MB.`, 'error');
                continue;
            }

            const documentData = {
                file: file,
                name: file.name,
                size: file.size,
                type: file.type,
                uploadedAt: new Date().toISOString(),
                processed: false
            };

            this.uploadedDocuments.push(documentData);
            this.displayUploadedFile(documentData);
        }
    }

    displayUploadedFile(documentData) {
        const container = document.getElementById('uploadedDocuments');
        if (!container) return;

        const fileItem = document.createElement('div');
        fileItem.className = 'uploaded-file-item';
        fileItem.setAttribute('data-file-name', documentData.name);
        
        fileItem.innerHTML = `
            <div class="file-info">
                <i class="fas fa-file-${this.getFileIcon(documentData.type)}"></i>
                <div class="file-details">
                    <div class="file-name">${documentData.name}</div>
                    <div class="file-size">${(documentData.size / 1024 / 1024).toFixed(2)} MB</div>
                </div>
            </div>
            <div class="file-actions">
                <button class="btn-remove" onclick="registration.removeFile('${documentData.name}')">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;

        container.appendChild(fileItem);
    }

    getFileIcon(type) {
        if (type === 'application/pdf') return 'pdf';
        if (type.startsWith('image/')) return 'image';
        return 'file';
    }

    removeFile(fileName) {
        this.uploadedDocuments = this.uploadedDocuments.filter(doc => doc.name !== fileName);
        const fileItem = document.querySelector(`[data-file-name="${fileName}"]`);
        if (fileItem) {
            fileItem.remove();
        }
    }

    async handleRegistration() {
        try {
            showNotification('Registering patient...', 'info');
            
            // Collect form data
            const formData = this.collectFormData();
            
            // Validate form data
            this.validateFormData(formData);
            
            // Register patient first
            const patientId = await FirebaseUtils.addPatient(formData);
            console.log('Patient registered with ID:', patientId);
            
            // Process uploaded documents and link them to the patient
            if (this.uploadedDocuments.length > 0) {
                await this.processDocumentsForPatient(patientId);
            }
            
            showNotification('Patient registered successfully!', 'success');
            
            // Redirect to history page with the new patient selected
            setTimeout(() => {
                localStorage.setItem('currentPatientId', patientId);
                window.location.href = 'history.html';
            }, 2000);
            
        } catch (error) {
            console.error('Registration error:', error);
            showNotification('Registration failed: ' + error.message, 'error');
        }
    }

    async processDocumentsForPatient(patientId) {
        showNotification('Processing uploaded documents...', 'info');
        
        try {
            for (const documentData of this.uploadedDocuments) {
                console.log('Processing document:', documentData.name);
                
                // Upload file to storage (if storage is available)
                let fileUrl = null;
                let filePath = null;
                
                if (window.storage) {
                    try {
                        const uploadPath = `patients/${patientId}/documents/${Date.now()}_${documentData.name}`;
                        const uploadResult = await FirebaseUtils.uploadFile(documentData.file, uploadPath);
                        fileUrl = uploadResult.downloadURL;
                        filePath = uploadResult.path;
                        console.log('File uploaded to:', fileUrl);
                    } catch (uploadError) {
                        console.warn('File upload failed, proceeding without file URL:', uploadError);
                    }
                }
                
                // Extract text from document
                const extractedText = await this.extractTextFromFile(documentData.file);
                console.log('Extracted text length:', extractedText.length);
                
                // Analyze the document
                const analysis = await this.analyzeDocument(extractedText, documentData);
                console.log('Document analysis completed');
                
                // Create medical analysis record linked to patient
                const analysisData = {
                    patientId: patientId, // This is the key connection!
                    fileName: documentData.name,
                    fileType: documentData.type,
                    fileSize: documentData.size,
                    fileUrl: fileUrl,
                    filePath: filePath,
                    extractedText: extractedText,
                    documentType: this.detectDocumentType(extractedText),
                    analysis: analysis,
                    summary: analysis.summary,
                    findings: analysis.findings,
                    recommendations: analysis.recommendations,
                    processedAt: firebase.firestore.FieldValue.serverTimestamp(),
                    createdAt: firebase.firestore.FieldValue.serverTimestamp()
                };
                
                // Save to medical_analyses collection with patient link
                const analysisId = await FirebaseUtils.addAnalysis(patientId, analysisData);
                console.log('Analysis saved with ID:', analysisId);
            }
            
            showNotification(`${this.uploadedDocuments.length} documents processed successfully!`, 'success');
            
        } catch (error) {
            console.error('Error processing documents:', error);
            showNotification('Error processing some documents: ' + error.message, 'error');
        }
    }

    async extractTextFromFile(file) {
        return new Promise((resolve) => {
            if (file.type === 'application/pdf') {
                // For PDF files - in real implementation, use PDF.js
                resolve(`[PDF Content Extracted from ${file.name}]\n\nSample medical document content for demonstration purposes.`);
            } else if (file.type.startsWith('image/')) {
                // For image files - in real implementation, use OCR
                resolve(`[Image Text Extracted from ${file.name}]\n\nSample medical report content extracted from image.`);
            } else {
                resolve(`Document: ${file.name}\nUnable to extract text from this file type.`);
            }
        });
    }

    async analyzeDocument(extractedText, documentData) {
        // Mock AI analysis - replace with actual AI service
        const analysisPrompt = `
        Analyze this medical document and provide:
        1. Summary of key information
        2. Important medical findings
        3. Recommendations for the patient
        
        Document: ${extractedText}
        `;

        // Simulated AI response
        return new Promise((resolve) => {
            setTimeout(() => {
                resolve({
                    summary: "Medical document analysis completed. Key health indicators reviewed.",
                    findings: [
                        "Document contains relevant medical information",
                        "Patient health status documented",
                        "Treatment recommendations provided"
                    ],
                    recommendations: [
                        "Continue current treatment plan",
                        "Schedule follow-up appointment",
                        "Monitor symptoms closely"
                    ],
                    analysisScore: 0.85,
                    documentType: this.detectDocumentType(extractedText)
                });
            }, 2000);
        });
    }

    detectDocumentType(text) {
        const textLower = text.toLowerCase();
        
        if (textLower.includes('prescription') || textLower.includes('medication')) {
            return 'Prescription';
        } else if (textLower.includes('lab') || textLower.includes('test result')) {
            return 'Lab Report';
        } else if (textLower.includes('x-ray') || textLower.includes('ct scan') || textLower.includes('mri')) {
            return 'Imaging Report';
        } else if (textLower.includes('discharge') || textLower.includes('hospital')) {
            return 'Hospital Discharge';
        } else {
            return 'Medical Document';
        }
    }

    collectFormData() {
        return {
            personalInfo: {
                firstName: document.getElementById('firstName').value,
                lastName: document.getElementById('lastName').value,
                dateOfBirth: document.getElementById('dateOfBirth').value,
                gender: document.getElementById('gender').value,
                ssn: document.getElementById('ssn').value
            },
            contactInfo: {
                phone: document.getElementById('phone').value,
                email: document.getElementById('email').value,
                address: document.getElementById('address').value,
                city: document.getElementById('city').value,
                state: document.getElementById('state').value,
                zipCode: document.getElementById('zipCode').value
            },
            medicalInfo: {
                bloodGroup: document.getElementById('bloodGroup').value,
                height: document.getElementById('height').value,
                weight: document.getElementById('weight').value,
                allergies: document.getElementById('allergies').value,
                medicalConditions: document.getElementById('medicalConditions').value,
                medications: document.getElementById('medications').value,
                emergencyContact: document.getElementById('emergencyContact').value,
                emergencyPhone: document.getElementById('emergencyPhone').value
            }
        };
    }

    validateFormData(formData) {
        const required = [
            { field: formData.personalInfo.firstName, name: 'First Name' },
            { field: formData.personalInfo.lastName, name: 'Last Name' },
            { field: formData.personalInfo.dateOfBirth, name: 'Date of Birth' },
            { field: formData.contactInfo.phone, name: 'Phone' },
            { field: formData.contactInfo.email, name: 'Email' }
        ];

        for (const item of required) {
            if (!item.field) {
                throw new Error(`${item.name} is required`);
            }
        }

        // Validate email format
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(formData.contactInfo.email)) {
            throw new Error('Please enter a valid email address');
        }
    }

    goToStep(step) {
        // Simple step navigation - you can implement this based on your form steps
        this.currentStep = step;
        console.log('Navigate to step:', step);
    }
}

// Initialize when page loads
let registration;
document.addEventListener('DOMContentLoaded', () => {
    registration = new PatientRegistration();
});