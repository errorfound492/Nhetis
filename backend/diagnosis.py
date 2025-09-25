import requests
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MedicalDiagnosisSystem:
    """
    Advanced Medical Diagnosis System using IBM Watson Machine Learning API
    Analyzes symptoms and patient medical history to provide comprehensive reports and prescriptions
    """
    
    def __init__(self):
        self.IBM_CONFIG = {
            "apiKey": "tCM_HG5UETpJl_sz5hOdpwykStgIgZpU87Dr065I8Eo4",
            "iamUrl": "https://iam.cloud.ibm.com/identity/token",
            "apiUrl": "https://us-south.ml.cloud.ibm.com/ml/v1-beta/generation/text?version=2023-05-29",
            "projectId": "676347d2-6bb3-401a-80e3-e681e3e7d154",
            
            # Updated list with working models - try Granite first (IBM's own models work better)
            "modelIds": [
                "ibm/granite-13b-instruct-v2",      # IBM's model - should work best
                "ibm/granite-13b-chat-v2",          # IBM alternative
                "meta-llama/llama-2-7b-chat",       # Smaller Llama model
                "google/flan-t5-xl",                # Google model
                "meta-llama/llama-2-13b-chat",      # Original that failed
                "google/flan-ul2"                   # Final fallback
            ],
            "currentModelIndex": 0
        }
        self.access_token = None
        self.token_expires_at = None
    
    def get_access_token(self) -> str:
        """
        Get IBM Cloud access token for API authentication
        """
        try:
            # Check if token is still valid
            if (self.access_token and self.token_expires_at and 
                datetime.now() < self.token_expires_at - timedelta(minutes=5)):
                return self.access_token
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            
            data = {
                'grant_type': 'urn:ibm:params:oauth:grant-type:apikey',
                'apikey': self.IBM_CONFIG['apiKey']
            }
            
            logger.info("Requesting new IBM Cloud access token...")
            response = requests.post(self.IBM_CONFIG['iamUrl'], headers=headers, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            self.access_token = token_data['access_token']
            # Token typically expires in 1 hour
            self.token_expires_at = datetime.now() + timedelta(seconds=token_data.get('expires_in', 3600))
            
            logger.info("Successfully obtained access token")
            return self.access_token
            
        except Exception as e:
            logger.error(f"Failed to get access token: {str(e)}")
            raise Exception(f"Authentication failed: {str(e)}")
    
    def create_diagnosis_prompt(self, symptoms: str, medical_history: str, patient_age: int = None, patient_gender: str = None) -> str:
        """
        Create a comprehensive diagnosis prompt for IBM Watson
        """
        prompt = f"""You are Dr. MedAssist, an experienced physician with expertise in diagnosis and treatment planning. 

PATIENT INFORMATION:
Current Symptoms: {symptoms}
Age: {patient_age if patient_age else 'Not specified'}
Gender: {patient_gender if patient_gender else 'Not specified'}

MEDICAL HISTORY:
{medical_history}

MEDICAL ANALYSIS TASK:
Provide a comprehensive medical assessment including:

1. DIFFERENTIAL DIAGNOSIS (list 3-5 most likely conditions)
2. RECOMMENDED TESTS (specific diagnostic tests needed)
3. TREATMENT PLAN (medications and dosages)
4. LIFESTYLE RECOMMENDATIONS
5. FOLLOW-UP SCHEDULE
6. RED FLAGS (warning signs to watch for)

RESPONSE FORMAT:
Diagnosis Analysis:
- Primary suspected condition: [condition name]
- Secondary possibilities: [list 2-3 other conditions]

Recommended Tests:
- [Test 1]: [reason]
- [Test 2]: [reason]

Treatment Plan:
- Medication 1: [name] [dosage] [frequency] [duration]
- Medication 2: [name] [dosage] [frequency] [duration]

Lifestyle Changes:
- [recommendation 1]
- [recommendation 2]

Follow-up: [timeline]

Warning Signs: [list concerning symptoms]

Begin analysis:"""

        return prompt

    def create_prescription_prompt(self, primary_diagnosis: str, symptoms: str, medical_history: str, patient_age: int = None) -> str:
        """
        Create a focused prescription prompt
        """
        prompt = f"""You are a licensed physician creating a prescription plan.

PRIMARY DIAGNOSIS: {primary_diagnosis}
CURRENT SYMPTOMS: {symptoms}
PATIENT AGE: {patient_age if patient_age else 'Adult'}

MEDICAL HISTORY:
{medical_history}

PRESCRIPTION TASK:
Create a detailed prescription plan considering:
1. Patient's current symptoms
2. Medical history and contraindications
3. Age-appropriate dosing
4. Drug interactions
5. Duration of treatment

PRESCRIPTION FORMAT:
Primary Medications:
1. [Drug name] [strength] - [frequency] for [duration]
   Purpose: [why prescribed]
   Instructions: [how to take]

2. [Drug name] [strength] - [frequency] for [duration]
   Purpose: [why prescribed]
   Instructions: [how to take]

Supportive Care:
- [OTC medication/supplement if needed]
- [Pain management if applicable]

Precautions:
- [Important warnings]
- [What to avoid]

Generate prescription:"""

        return prompt

    def call_ibm_watson(self, prompt: str, model_index: int = 0) -> Dict:
        """
        Call IBM Watson Machine Learning API with the medical prompt
        """
        try:
            access_token = self.get_access_token()
            
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {access_token}'
            }
            
            current_model = self.IBM_CONFIG['modelIds'][model_index]
            self.IBM_CONFIG['currentModelIndex'] = model_index  # Update current index
            
            # Optimized parameters for medical analysis
            parameters = {
                "decoding_method": "greedy",        # Most consistent for medical advice
                "max_new_tokens": 1200,            # Allow comprehensive response
                "min_new_tokens": 300,             # Ensure detailed analysis
                "temperature": 0.2,                # Low temperature for medical accuracy
                "top_p": 0.8,                      # Focused generation
                "repetition_penalty": 1.2          # Avoid repetitive content
            }
            
            payload = {
                "model_id": current_model,
                "input": prompt,
                "parameters": parameters,
                "project_id": self.IBM_CONFIG['projectId']
            }
            
            logger.info(f"Calling IBM Watson with model: {current_model}")
            logger.info(f"Processing medical analysis...")
            
            response = requests.post(
                self.IBM_CONFIG['apiUrl'],
                headers=headers,
                json=payload,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info("Successfully received response from IBM Watson")
                
                if 'results' in result and len(result['results']) > 0:
                    generated_text = result['results'][0].get('generated_text', '').strip()
                    logger.info(f"Generated medical analysis: {len(generated_text)} characters")
                    
                    if not generated_text or len(generated_text.strip()) < 50:
                        logger.warning("Received insufficient medical analysis")
                        raise Exception("Insufficient response from medical AI")
                
                return result
            else:
                logger.error(f"IBM Watson API error: {response.status_code} - {response.text}")
                raise Exception(f"API call failed: {response.status_code}")
                
        except Exception as e:
            logger.error(f"Error calling IBM Watson with model {current_model}: {str(e)}")
            
            # Try next model if available
            if model_index < len(self.IBM_CONFIG['modelIds']) - 1:
                logger.info(f"Trying next model: {self.IBM_CONFIG['modelIds'][model_index + 1]}")
                return self.call_ibm_watson(prompt, model_index + 1)
            else:
                raise Exception(f"All models failed. Last error: {str(e)}")

    def parse_medical_response(self, generated_text: str) -> Dict:
        """
        Parse the AI-generated medical response into structured format
        """
        try:
            # Initialize response structure
            parsed_response = {
                'primary_diagnosis': '',
                'differential_diagnosis': [],
                'recommended_tests': [],
                'medications': [],
                'lifestyle_recommendations': [],
                'follow_up': '',
                'warning_signs': [],
                'full_analysis': generated_text
            }
            
            lines = generated_text.split('\n')
            current_section = None
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Identify sections
                line_lower = line.lower()
                if 'primary suspected' in line_lower or 'primary diagnosis' in line_lower:
                    current_section = 'primary_diagnosis'
                    # Extract diagnosis from line
                    match = re.search(r'(?:primary suspected condition|primary diagnosis):\s*(.+)', line, re.IGNORECASE)
                    if match:
                        parsed_response['primary_diagnosis'] = match.group(1).strip()
                elif 'secondary possibilities' in line_lower or 'differential' in line_lower:
                    current_section = 'differential_diagnosis'
                elif 'recommended tests' in line_lower or 'diagnostic tests' in line_lower:
                    current_section = 'recommended_tests'
                elif 'treatment plan' in line_lower or 'medications' in line_lower:
                    current_section = 'medications'
                elif 'lifestyle' in line_lower or 'recommendations' in line_lower:
                    current_section = 'lifestyle_recommendations'
                elif 'follow-up' in line_lower or 'follow up' in line_lower:
                    current_section = 'follow_up'
                    # Extract follow-up info
                    match = re.search(r'follow[-\s]?up:\s*(.+)', line, re.IGNORECASE)
                    if match:
                        parsed_response['follow_up'] = match.group(1).strip()
                elif 'warning signs' in line_lower or 'red flags' in line_lower:
                    current_section = 'warning_signs'
                elif line.startswith('- ') or line.startswith('• ') or re.match(r'^\d+\.', line):
                    # Parse list items based on current section
                    item = re.sub(r'^[-•\d.\s]+', '', line).strip()
                    if item and current_section:
                        if current_section == 'differential_diagnosis':
                            parsed_response['differential_diagnosis'].append(item)
                        elif current_section == 'recommended_tests':
                            parsed_response['recommended_tests'].append(item)
                        elif current_section == 'medications':
                            parsed_response['medications'].append(item)
                        elif current_section == 'lifestyle_recommendations':
                            parsed_response['lifestyle_recommendations'].append(item)
                        elif current_section == 'warning_signs':
                            parsed_response['warning_signs'].append(item)
            
            return parsed_response
            
        except Exception as e:
            logger.error(f"Error parsing medical response: {str(e)}")
            return {
                'primary_diagnosis': 'Analysis parsing failed',
                'differential_diagnosis': [],
                'recommended_tests': [],
                'medications': [],
                'lifestyle_recommendations': [],
                'follow_up': '',
                'warning_signs': [],
                'full_analysis': generated_text
            }

    def generate_comprehensive_report(self, symptoms: str, medical_history: str, 
                                    patient_age: int = None, patient_gender: str = None) -> Dict:
        """
        Generate comprehensive medical report with diagnosis and treatment recommendations
        """
        try:
            logger.info("Starting comprehensive medical diagnosis...")
            
            # Step 1: Generate primary diagnosis
            diagnosis_prompt = self.create_diagnosis_prompt(symptoms, medical_history, patient_age, patient_gender)
            
            # Call IBM Watson for diagnosis
            ai_response = self.call_ibm_watson(diagnosis_prompt)
            
            # Extract generated text
            generated_text = ""
            if 'results' in ai_response and len(ai_response['results']) > 0:
                generated_text = ai_response['results'][0].get('generated_text', '').strip()
            
            if not generated_text:
                raise Exception("No diagnosis generated by AI")
            
            # Step 2: Parse the medical response
            parsed_diagnosis = self.parse_medical_response(generated_text)
            
            # Step 3: Generate focused prescription if primary diagnosis available
            prescription_text = ""
            if parsed_diagnosis['primary_diagnosis']:
                try:
                    prescription_prompt = self.create_prescription_prompt(
                        parsed_diagnosis['primary_diagnosis'], symptoms, medical_history, patient_age
                    )
                    prescription_response = self.call_ibm_watson(prescription_prompt)
                    
                    if 'results' in prescription_response and len(prescription_response['results']) > 0:
                        prescription_text = prescription_response['results'][0].get('generated_text', '').strip()
                        
                except Exception as rx_error:
                    logger.warning(f"Prescription generation failed: {rx_error}")
                    prescription_text = "Prescription generation failed - consult physician"
            
            # Step 4: Compile comprehensive report
            report = {
                'success': True,
                'patient_info': {
                    'symptoms': symptoms,
                    'age': patient_age,
                    'gender': patient_gender,
                    'medical_history_length': len(medical_history)
                },
                'diagnosis': {
                    'primary_diagnosis': parsed_diagnosis['primary_diagnosis'],
                    'differential_diagnosis': parsed_diagnosis['differential_diagnosis'],
                    'confidence_level': self._assess_confidence(parsed_diagnosis)
                },
                'diagnostic_tests': parsed_diagnosis['recommended_tests'],
                'treatment_plan': {
                    'medications': parsed_diagnosis['medications'],
                    'prescription_details': prescription_text,
                    'lifestyle_changes': parsed_diagnosis['lifestyle_recommendations']
                },
                'follow_up': {
                    'schedule': parsed_diagnosis['follow_up'],
                    'warning_signs': parsed_diagnosis['warning_signs']
                },
                'metadata': {
                    'analysis_date': datetime.now().isoformat(),
                    'model_used': self.IBM_CONFIG['modelIds'][self.IBM_CONFIG['currentModelIndex']],
                    'response_length': len(generated_text),
                    'prescription_length': len(prescription_text)
                },
                'full_ai_analysis': generated_text,
                'full_prescription': prescription_text
            }
            
            logger.info("Comprehensive medical report generated successfully")
            return report
            
        except Exception as e:
            logger.error(f"Medical diagnosis failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat(),
                'attempted_models': self.IBM_CONFIG['modelIds'][:self.IBM_CONFIG.get('currentModelIndex', 0) + 1]
            }

    def _assess_confidence(self, parsed_diagnosis: Dict) -> str:
        """
        Assess confidence level based on diagnosis completeness
        """
        score = 0
        
        if parsed_diagnosis['primary_diagnosis']:
            score += 40
        if len(parsed_diagnosis['differential_diagnosis']) >= 2:
            score += 20
        if len(parsed_diagnosis['recommended_tests']) >= 2:
            score += 20
        if len(parsed_diagnosis['medications']) >= 1:
            score += 10
        if parsed_diagnosis['follow_up']:
            score += 10
        
        if score >= 80:
            return "High"
        elif score >= 60:
            return "Medium"
        elif score >= 40:
            return "Low"
        else:
            return "Very Low"

    def quick_symptom_analysis(self, symptoms: str) -> str:
        """
        Quick analysis for simple symptom input (like from symptomgather.py)
        """
        try:
            simple_prompt = f"""You are a medical assistant. Analyze these symptoms and provide a brief assessment:

SYMPTOMS: {symptoms}

Provide a short analysis including:
1. Most likely condition
2. Severity level (Mild/Moderate/Severe)
3. Immediate action needed (Yes/No)

Keep response under 150 words.

Analysis:"""

            # Use faster, lighter parameters for quick analysis
            access_token = self.get_access_token()
            
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {access_token}'
            }
            
            parameters = {
                "decoding_method": "greedy",
                "max_new_tokens": 200,
                "min_new_tokens": 50,
                "temperature": 0.1,
                "repetition_penalty": 1.1
            }
            
            payload = {
                "model_id": self.IBM_CONFIG['modelIds'][0],
                "input": simple_prompt,
                "parameters": parameters,
                "project_id": self.IBM_CONFIG['projectId']
            }
            
            response = requests.post(
                self.IBM_CONFIG['apiUrl'],
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                if 'results' in result and len(result['results']) > 0:
                    return result['results'][0].get('generated_text', '').strip()
            
            return "Unable to analyze symptoms at this time"
            
        except Exception as e:
            logger.error(f"Quick symptom analysis failed: {str(e)}")
            return f"Analysis failed: {str(e)}"

def display_medical_report(report: Dict):
    """
    Display simplified medical report with only essential information
    """
    if not report['success']:
        print(f"❌ Medical Analysis Failed: {report.get('error', 'Unknown error')}")
        return
    
    # Diagnosis
    diagnosis = report['diagnosis']
    print(f"\n🩺 DIAGNOSIS:")
    print(f"{diagnosis['primary_diagnosis']}")
    
    # Treatment Plan - Medications
    treatment = report['treatment_plan']
    if treatment['medications']:
        print(f"\n💊 MEDICATIONS:")
        for med in treatment['medications']:
            print(f"• {med}")
    
    # Detailed Prescription if available
    if treatment['prescription_details']:
        print(f"\n📋 TREATMENT PLAN:")
        # Extract only the medication details, remove extra formatting
        prescription_lines = treatment['prescription_details'].split('\n')
        for line in prescription_lines:
            line = line.strip()
            if line and not line.startswith('PRESCRIPTION') and not line.startswith('Primary Medications'):
                # Clean up the line - remove excessive formatting
                if line.startswith('1.') or line.startswith('2.') or line.startswith('3.'):
                    print(f"• {line}")
                elif line.startswith('Purpose:') or line.startswith('Instructions:'):
                    print(f"  {line}")
                elif line.startswith('Supportive Care:'):
                    print(f"\n{line}")
                elif line.startswith('Precautions:'):
                    print(f"\n⚠️ PRECAUTIONS:")
                elif line.startswith('-') and 'Supportive Care:' in treatment['prescription_details']:
                    print(f"• {line[1:].strip()}")
    
    # Lifestyle Recommendations
    if treatment['lifestyle_changes']:
        print(f"\n🏃 RECOMMENDATIONS:")
        for rec in treatment['lifestyle_changes']:
            print(f"• {rec}")
    
    # Follow-up and Warning Signs (simplified)
    follow_up = report['follow_up']
    if follow_up['schedule']:
        print(f"\n📅 FOLLOW-UP:")
        print(f"• {follow_up['schedule']}")
    
    if follow_up['warning_signs']:
        print(f"\n⚠️ WARNING SIGNS:")
        for sign in follow_up['warning_signs']:
            print(f"• {sign}")

def simple_diagnosis_analysis(symptoms: str, medical_history: str, patient_age: int = None, patient_gender: str = None):
    """
    Simplified function that directly prints the essential medical information
    """
    # Initialize diagnosis system
    diagnosis_system = MedicalDiagnosisSystem()
    
    # Generate comprehensive report
    report = diagnosis_system.generate_comprehensive_report(
        symptoms=symptoms,
        medical_history=medical_history,
        patient_age=patient_age,
        patient_gender=patient_gender
    )
    
    # Display only the essential information
    display_medical_report(report)

def quick_diagnosis(symptoms: str) -> str:
    """
    Ultra-simplified diagnosis that returns just the key information as a string
    """
    try:
        diagnosis_system = MedicalDiagnosisSystem()
        
        # Create a simple prompt for quick diagnosis
        simple_prompt = f"""You are a doctor. Patient has these symptoms: {symptoms}

Provide only:
1. Most likely condition
2. Main medication needed
3. One key recommendation

Format:
Condition: [diagnosis]
Medication: [drug name and dosage]  
Recommendation: [main advice]

Response:"""

        # Get AI response
        access_token = diagnosis_system.get_access_token()
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {access_token}'
        }
        
        parameters = {
            "decoding_method": "greedy",
            "max_new_tokens": 150,
            "temperature": 0.1,
            "repetition_penalty": 1.1
        }
        
        payload = {
            "model_id": diagnosis_system.IBM_CONFIG['modelIds'][0],
            "input": simple_prompt,
            "parameters": parameters,
            "project_id": diagnosis_system.IBM_CONFIG['projectId']
        }
        
        response = requests.post(
            diagnosis_system.IBM_CONFIG['apiUrl'],
            headers=headers,
            json=payload,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            if 'results' in result and len(result['results']) > 0:
                return result['results'][0].get('generated_text', '').strip()
        
        return "Unable to provide diagnosis at this time"
        
    except Exception as e:
        logger.error(f"Quick diagnosis failed: {str(e)}")
        return f"Diagnosis failed: {str(e)}"

def main():
    """
    Example usage with simplified output
    """
    # Sample patient data
    sample_symptoms = "Severe headache-Fever-Nausea-Dizziness-Light sensitivity"
    
    sample_medical_history = """
    Previous episodes of migraines in family history
    Recent stress at work
    No known allergies
    Takes multivitamin daily
    No chronic conditions
    Over-the-counter pain relievers not helping
    """
    
    print("🏥 Medical Diagnosis Analysis")
    print("="*40)
    
    # Use simplified analysis
    simple_diagnosis_analysis(
        symptoms=sample_symptoms,
        medical_history=sample_medical_history,
        patient_age=45
    )
    
    print("\n" + "="*40)
    print("🚀 QUICK DIAGNOSIS EXAMPLE:")
    print("="*40)
    
    # Example of ultra-quick diagnosis
    quick_result = quick_diagnosis("Cough-Fever-Sore throat")
    print(quick_result)

if __name__ == "__main__":
    main()