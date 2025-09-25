class SymptomAssessment {
    constructor() {
        this.currentPatient = null;
        this.assessmentData = {
            symptoms: [],
            responses: [],
            currentStep: 0
        };
        this.questions = this.getSymptomQuestions();
        this.initializeEventListeners();
        this.loadPatients();
    }

    initializeEventListeners() {
        // Patient selector
        document.getElementById('symptomPatientSelector').addEventListener('change', (e) => {
            if (e.target.value) {
                this.selectPatient(e.target.value);
            } else {
                this.disableAssessment();
            }
        });

        // Start assessment button
        document.getElementById('startAssessmentBtn').addEventListener('click', () => {
            this.startAssessment();
        });

        // Chat form
        document.getElementById('symptomForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleUserInput();
        });
    }

    async loadPatients() {
        try {
            const patients = await FirebaseUtils.getAllPatients();
            this.populatePatientSelector(patients);
        } catch (error) {
            console.error('Error loading patients:', error);
            showNotification('Error loading patients: ' + error.message, 'error');
        }
    }

    populatePatientSelector(patients) {
        const selector = document.getElementById('symptomPatientSelector');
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
            this.enableAssessment();
        } catch (error) {
            console.error('Error selecting patient:', error);
            showNotification('Error loading patient data', 'error');
        }
    }

    enableAssessment() {
        document.getElementById('startAssessmentBtn').disabled = false;
        document.getElementById('startAssessmentBtn').nextElementSibling.textContent = 
            `Ready to assess symptoms for ${this.currentPatient.personalInfo.firstName}`;
    }

    disableAssessment() {
        document.getElementById('startAssessmentBtn').disabled = true;
        document.getElementById('startAssessmentBtn').nextElementSibling.textContent = 
            'Please select a patient first';
        this.hideAssessmentSections();
    }

    startAssessment() {
        this.resetAssessment();
        this.showAssessmentInterface();
        this.askNextQuestion();
    }

    resetAssessment() {
        this.assessmentData = {
            symptoms: [],
            responses: [],
            currentStep: 0
        };
        document.getElementById('chatMessages').innerHTML = '';
        document.getElementById('optionButtons').innerHTML = '';
    }

    showAssessmentInterface() {
        document.getElementById('startAssessmentSection').classList.add('hidden');
        document.getElementById('symptomCheckerSection').classList.remove('hidden');
        document.getElementById('symptomInput').disabled = false;
        document.getElementById('sendButton').disabled = false;
    }

    hideAssessmentSections() {
        document.getElementById('startAssessmentSection').classList.remove('hidden');
        document.getElementById('symptomCheckerSection').classList.add('hidden');
        document.getElementById('assessmentResults').classList.add('hidden');
    }

    askNextQuestion() {
        const question = this.questions[this.assessmentData.currentStep];
        if (!question) {
            this.completeAssessment();
            return;
        }

        this.addAIMessage(question.text);
        
        if (question.type === 'multiple_choice') {
            this.showOptions(question.options);
            this.disableTextInput();
        } else {
            this.enableTextInput();
            this.hideOptions();
        }
    }

    addAIMessage(text) {
        const messagesContainer = document.getElementById('chatMessages');
        const messageDiv = document.createElement('div');
        messageDiv.className = 'chat-message ai';
        messageDiv.innerHTML = `
            <div class="message-content">
                <i class="fas fa-robot" style="margin-right: 0.5rem;"></i>
                ${text}
            </div>
        `;
        messagesContainer.appendChild(messageDiv);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    addUserMessage(text) {
        const messagesContainer = document.getElementById('chatMessages');
        const messageDiv = document.createElement('div');
        messageDiv.className = 'chat-message user';
        messageDiv.innerHTML = `
            <div class="message-content">${text}</div>
        `;
        messagesContainer.appendChild(messageDiv);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    showOptions(options) {
        const optionsContainer = document.getElementById('optionButtons');
        optionsContainer.innerHTML = '';
        
        options.forEach(option => {
            const button = document.createElement('button');
            button.className = 'option-button';
            button.textContent = option.text;
            button.addEventListener('click', () => {
                this.handleOptionClick(option);
            });
            optionsContainer.appendChild(button);
        });
    }

    hideOptions() {
        document.getElementById('optionButtons').innerHTML = '';
    }

    enableTextInput() {
        document.getElementById('symptomInput').disabled = false;
        document.getElementById('sendButton').disabled = false;
    }

    disableTextInput() {
        document.getElementById('symptomInput').disabled = true;
        document.getElementById('sendButton').disabled = true;
    }

    handleOptionClick(option) {
        this.addUserMessage(option.text);
        this.processResponse(option.value);
        this.hideOptions();
        this.nextQuestion();
    }

    handleUserInput() {
        const input = document.getElementById('symptomInput');
        const text = input.value.trim();
        
        if (!text) return;

        this.addUserMessage(text);
        this.processResponse(text);
        input.value = '';
        this.nextQuestion();
    }

    processResponse(response) {
        const question = this.questions[this.assessmentData.currentStep];
        this.assessmentData.responses.push({
            question: question.text,
            answer: response,
            step: this.assessmentData.currentStep
        });

        // Process symptoms
        if (question.symptom_extraction) {
            this.extractSymptoms(response);
        }
    }

    extractSymptoms(response) {
        // Simple symptom extraction (in real app, use NLP)
        const commonSymptoms = [
            'headache', 'fever', 'cough', 'fatigue', 'nausea', 'dizziness',
            'chest pain', 'shortness of breath', 'sore throat', 'runny nose',
            'muscle aches', 'abdominal pain', 'diarrhea', 'vomiting'
        ];

        const responseText = response.toLowerCase();
        commonSymptoms.forEach(symptom => {
            if (responseText.includes(symptom) && !this.assessmentData.symptoms.includes(symptom)) {
                this.assessmentData.symptoms.push(symptom);
            }
        });
    }

    nextQuestion() {
        this.assessmentData.currentStep++;
        setTimeout(() => {
            this.askNextQuestion();
        }, 1000);
    }

    async completeAssessment() {
        this.addAIMessage("Thank you for providing all the information. Let me analyze your symptoms and provide recommendations...");
        
        try {
            const assessment = this.generateAssessment();
            await this.saveAssessment(assessment);
            this.displayResults(assessment);
        } catch (error) {
            console.error('Error completing assessment:', error);
            showNotification('Error completing assessment', 'error');
        }
    }

    generateAssessment() {
        // Mock AI analysis - in real app, integrate with medical AI
        const mockRecommendations = [
            {
                condition: "Common Cold",
                probability: 0.7,
                recommendations: [
                    "Get plenty of rest",
                    "Stay hydrated",
                    "Consider over-the-counter pain relievers",
                    "Monitor symptoms for 7-10 days"
                ],
                urgency: "low"
            },
            {
                condition: "Seasonal Allergies",
                probability: 0.3,
                recommendations: [
                    "Avoid known allergens",
                    "Consider antihistamines",
                    "Use air purifier indoors",
                    "Consult allergist if symptoms persist"
                ],
                urgency: "low"
            }
        ];

        return {
            patientId: this.currentPatient.id,
            symptoms: this.assessmentData.symptoms,
            responses: this.assessmentData.responses,
            analysis: mockRecommendations,
            recommendations: this.generateGeneralRecommendations(),
            urgency: this.assessUrgency(),
            completedAt: new Date().toISOString()
        };
    }

    generateGeneralRecommendations() {
        const symptoms = this.assessmentData.symptoms;
        const recommendations = [];

        if (symptoms.includes('fever')) {
            recommendations.push("Monitor temperature regularly");
            recommendations.push("Stay hydrated with plenty of fluids");
        }

        if (symptoms.includes('cough')) {
            recommendations.push("Use throat lozenges or warm salt water gargle");
            recommendations.push("Avoid irritants like smoke");
        }

        if (symptoms.length === 0) {
            recommendations.push("Continue maintaining good health habits");
            recommendations.push("Regular checkups are recommended");
        }

        recommendations.push("Consult healthcare provider if symptoms worsen");
        return recommendations;
    }

    assessUrgency() {
        const urgentSymptoms = ['chest pain', 'shortness of breath', 'severe headache'];
        const hasUrgentSymptoms = this.assessmentData.symptoms.some(symptom => 
            urgentSymptoms.some(urgent => symptom.includes(urgent))
        );

        return hasUrgentSymptoms ? 'high' : 'low';
    }

    async saveAssessment(assessment) {
        try {
            await FirebaseUtils.addSymptomAssessment(this.currentPatient.id, assessment);
            showNotification('Assessment completed and saved!', 'success');
        } catch (error) {
            console.error('Error saving assessment:', error);
            throw error;
        }
    }

    displayResults(assessment) {
        const resultsContainer = document.getElementById('assessmentResults');
        const contentContainer = document.getElementById('assessmentContent');

        const urgencyColor = assessment.urgency === 'high' ? 'var(--accent-color)' : 'var(--secondary-color)';

        contentContainer.innerHTML = `
            <div class="assessment-summary">
                <div class="urgency-indicator" style="background: ${urgencyColor}; color: white; padding: 0.5rem 1rem; border-radius: 4px; text-align: center; margin-bottom: 1rem;">
                    <strong>Urgency Level: ${assessment.urgency.toUpperCase()}</strong>
                </div>
                
                <div class="symptoms-detected">
                    <h4>Reported Symptoms</h4>
                    <div class="symptom-tags">
                        ${assessment.symptoms.map(symptom => 
                            `<span class="symptom-tag">${symptom}</span>`
                        ).join('')}
                        ${assessment.symptoms.length === 0 ? '<span class="text-secondary">No specific symptoms detected</span>' : ''}
                    </div>
                </div>

                <div class="possible-conditions">
                    <h4>Possible Conditions</h4>
                    ${assessment.analysis.map(condition => `
                        <div class="condition-item">
                            <div class="condition-header">
                                <strong>${condition.condition}</strong>
                                <span class="probability">${Math.round(condition.probability * 100)}% match</span>
                            </div>
                            <ul class="condition-recommendations">
                                ${condition.recommendations.map(rec => `<li>${rec}</li>`).join('')}
                            </ul>
                        </div>
                    `).join('')}
                </div>

                <div class="general-recommendations">
                    <h4>General Recommendations</h4>
                    <ul>
                        ${assessment.recommendations.map(rec => `<li>${rec}</li>`).join('')}
                    </ul>
                </div>

                <div class="disclaimer" style="background: var(--bg-secondary); padding: 1rem; border-radius: 4px; margin-top: 1rem;">
                    <p><strong>Disclaimer:</strong> This assessment is for informational purposes only and should not replace professional medical advice. Please consult with a healthcare provider for proper diagnosis and treatment.</p>
                </div>
            </div>
        `;

        resultsContainer.classList.remove('hidden');
        resultsContainer.scrollIntoView({ behavior: 'smooth' });
    }

    getSymptomQuestions() {
        return [
            {
                text: "Hello! I'm here to help assess your symptoms. What brings you here today? Please describe your main concern.",
                type: "text_input",
                symptom_extraction: true
            },
            {
                text: "How long have you been experiencing these symptoms?",
                type: "multiple_choice",
                options: [
                    { text: "Less than 24 hours", value: "less_than_24h" },
                    { text: "1-3 days", value: "1_3_days" },
                    { text: "4-7 days", value: "4_7_days" },
                    { text: "More than a week", value: "more_than_week" }
                ]
            },
            {
                text: "On a scale of 1-10, how would you rate the severity of your symptoms?",
                type: "multiple_choice",
                options: [
                    { text: "1-2 (Mild)", value: "mild" },
                    { text: "3-4 (Mild to Moderate)", value: "mild_moderate" },
                    { text: "5-6 (Moderate)", value: "moderate" },
                    { text: "7-8 (Moderate to Severe)", value: "moderate_severe" },
                    { text: "9-10 (Severe)", value: "severe" }
                ]
            },
            {
                text: "Are you currently taking any medications or have any known allergies?",
                type: "text_input"
            },
            {
                text: "Have you tried any home remedies or treatments for these symptoms?",
                type: "text_input"
            }
        ];
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    new SymptomAssessment();
});