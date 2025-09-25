import requests
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class InsuranceCoverageAnalyzer:
    """
    Insurance Coverage Analysis using IBM Watson Machine Learning API
    Analyzes patient history, insurance details, and treatment costs to predict coverage amounts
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
    
    def parse_insurance_data(self, insurance_text: str) -> Dict:
        """
        Extract insurance policy details from text
        """
        insurance_info = {
            'provider': 'Unknown',
            'policy_type': 'Unknown',
            'deductible': 0,
            'copay': 0,
            'coverage_limit': 0,
            'out_of_pocket_max': 0,
            'in_network_coverage': 80,
            'out_of_network_coverage': 60,
            'pre_existing_waiting': 0,
            'room_rent_limit': 0,
            'pharmacy_coverage': 80
        }
        
        text = insurance_text.lower()
        
        # Extract provider
        providers = ['aetna', 'blue cross', 'united healthcare', 'cigna', 'anthem', 'humana', 'kaiser', 'medicaid', 'medicare']
        for provider in providers:
            if provider in text:
                insurance_info['provider'] = provider.title()
                break
        
        # Extract policy type
        if 'hmo' in text:
            insurance_info['policy_type'] = 'HMO'
        elif 'ppo' in text:
            insurance_info['policy_type'] = 'PPO'
        elif 'epo' in text:
            insurance_info['policy_type'] = 'EPO'
        elif 'pos' in text:
            insurance_info['policy_type'] = 'POS'
        
        # Extract monetary values
        deductible_match = re.search(r'deductible[:\s]*\$?(\d+(?:,\d{3})*)', text)
        if deductible_match:
            insurance_info['deductible'] = int(deductible_match.group(1).replace(',', ''))
        
        copay_match = re.search(r'copay[:\s]*\$?(\d+)', text)
        if copay_match:
            insurance_info['copay'] = int(copay_match.group(1))
        
        coverage_match = re.search(r'coverage limit[:\s]*\$?(\d+(?:,\d{3})*)', text)
        if coverage_match:
            insurance_info['coverage_limit'] = int(coverage_match.group(1).replace(',', ''))
        
        out_pocket_match = re.search(r'out.of.pocket[:\s]*\$?(\d+(?:,\d{3})*)', text)
        if out_pocket_match:
            insurance_info['out_of_pocket_max'] = int(out_pocket_match.group(1).replace(',', ''))
        
        # Extract coverage percentages
        in_network_match = re.search(r'in.network[:\s]*(\d+)%', text)
        if in_network_match:
            insurance_info['in_network_coverage'] = int(in_network_match.group(1))
        
        out_network_match = re.search(r'out.of.network[:\s]*(\d+)%', text)
        if out_network_match:
            insurance_info['out_of_network_coverage'] = int(out_network_match.group(1))
        
        return insurance_info
    
    def parse_treatment_data(self, treatment_text: str) -> Dict:
        """
        Extract treatment details and costs from text
        """
        treatments = []
        total_cost = 0
        
        # Split into treatment sections
        sections = re.split(r'\n\s*\n', treatment_text)
        
        for section in sections:
            section = section.strip()
            if not section:
                continue
            
            # Extract treatment details
            treatment = {
                'description': '',
                'cost': 0,
                'date': 'Unknown',
                'type': 'General',
                'urgency': 'Routine'
            }
            
            # Extract date
            date_patterns = [
                r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
                r'(\w+ \d{1,2}, \d{4})',
                r'(\d{1,2} \w+ \d{4})',
                r'(\w+ \d{4})'
            ]
            
            for pattern in date_patterns:
                date_match = re.search(pattern, section)
                if date_match:
                    treatment['date'] = date_match.group(1)
                    break
            
            # Extract cost
            cost_match = re.search(r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)', section)
            if cost_match:
                treatment['cost'] = float(cost_match.group(1).replace(',', ''))
                total_cost += treatment['cost']
            
            # Determine treatment type
            section_lower = section.lower()
            if any(word in section_lower for word in ['surgery', 'operation', 'procedure']):
                treatment['type'] = 'Surgery'
                treatment['urgency'] = 'High'
            elif any(word in section_lower for word in ['emergency', 'urgent', 'critical']):
                treatment['type'] = 'Emergency'
                treatment['urgency'] = 'Critical'
            elif any(word in section_lower for word in ['consultation', 'visit', 'checkup']):
                treatment['type'] = 'Consultation'
                treatment['urgency'] = 'Routine'
            elif any(word in section_lower for word in ['test', 'lab', 'scan', 'x-ray', 'mri']):
                treatment['type'] = 'Diagnostic'
                treatment['urgency'] = 'Medium'
            elif any(word in section_lower for word in ['medication', 'prescription', 'drug']):
                treatment['type'] = 'Medication'
                treatment['urgency'] = 'Routine'
            
            treatment['description'] = section[:200] + '...' if len(section) > 200 else section
            treatments.append(treatment)
        
        return {
            'treatments': treatments,
            'total_cost': total_cost,
            'treatment_count': len(treatments)
        }
    
    def create_insurance_analysis_prompt(self, patient_history: str, insurance_info: Dict, treatment_data: Dict) -> str:
        """
        Create a prompt for insurance coverage analysis
        """
        prompt = f"""Insurance Coverage Analysis

PATIENT HISTORY:
{patient_history[:500]}...

INSURANCE DETAILS:
- Provider: {insurance_info['provider']}
- Policy Type: {insurance_info['policy_type']}
- Deductible: ${insurance_info['deductible']:,}
- Copay: ${insurance_info['copay']}
- Coverage Limit: ${insurance_info['coverage_limit']:,}
- Out-of-Pocket Max: ${insurance_info['out_of_pocket_max']:,}
- In-Network Coverage: {insurance_info['in_network_coverage']}%
- Out-of-Network Coverage: {insurance_info['out_of_network_coverage']}%

TREATMENT DETAILS:
- Total Treatment Cost: ${treatment_data['total_cost']:,.2f}
- Number of Treatments: {treatment_data['treatment_count']}

TREATMENTS:"""
        
        for i, treatment in enumerate(treatment_data['treatments'][:5], 1):
            prompt += f"\n{i}. {treatment['type']} - ${treatment['cost']:,.2f} ({treatment['date']})"
        
        prompt += """\n\nAnalysis:
Based on this insurance policy and treatment costs, the coverage analysis shows:

1. Estimated Coverage Amount:"""
        
        return prompt
    
    def call_ibm_watson(self, prompt: str, model_index: int = 0) -> Dict:
        """
        Call IBM Watson Machine Learning API with the insurance analysis prompt
        """
        try:
            access_token = self.get_access_token()
            
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {access_token}'
            }
            
            current_model = self.IBM_CONFIG['modelIds'][model_index]
            self.IBM_CONFIG['currentModelIndex'] = model_index  # Update current index
            
            # Conservative parameters for insurance analysis
            parameters = {
                "decoding_method": "greedy",     # Most predictable
                "max_new_tokens": 800,          # Reasonable limit
                "min_new_tokens": 50,           # Ensure some response
                "temperature": 0.2,             # Low temperature for accuracy
                "repetition_penalty": 1.1       # Avoid repetition
            }
            
            payload = {
                "model_id": current_model,
                "input": prompt,
                "parameters": parameters,
                "project_id": self.IBM_CONFIG['projectId']
            }
            
            logger.info(f"Calling IBM Watson with model: {current_model}")
            logger.info(f"Prompt length: {len(prompt)} characters")
            
            response = requests.post(
                self.IBM_CONFIG['apiUrl'],
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info("Successfully received response from IBM Watson")
                
                # Log the actual response for debugging
                if 'results' in result and len(result['results']) > 0:
                    generated_text = result['results'][0].get('generated_text', '').strip()
                    logger.info(f"Generated text length: {len(generated_text)} characters")
                    logger.info(f"Generated text preview: '{generated_text[:200]}...'")
                    
                    # Check if response is actually meaningful
                    if not generated_text or len(generated_text.strip()) < 5:
                        logger.warning("Received empty or very short response")
                        raise Exception("Empty response from model")
                
                return result
            else:
                logger.error(f"IBM Watson API error: {response.status_code} - {response.text}")
                raise Exception(f"API call failed: {response.status_code} - {response.text}")
                
        except Exception as e:
            logger.error(f"Error calling IBM Watson with model {current_model}: {str(e)}")
            
            # Try next model if available
            if model_index < len(self.IBM_CONFIG['modelIds']) - 1:
                logger.info(f"Trying next model: {self.IBM_CONFIG['modelIds'][model_index + 1]}")
                return self.call_ibm_watson(prompt, model_index + 1)
            else:
                raise Exception(f"All models failed. Last error: {str(e)}")
    
    def calculate_coverage_rule_based(self, insurance_info: Dict, treatment_data: Dict, patient_history: str) -> Dict:
        """
        Calculate insurance coverage using rule-based logic
        """
        total_cost = treatment_data['total_cost']
        deductible = insurance_info['deductible']
        coverage_percent = insurance_info['in_network_coverage'] / 100
        copay = insurance_info['copay']
        out_of_pocket_max = insurance_info['out_of_pocket_max']
        coverage_limit = insurance_info['coverage_limit']
        
        # Calculate coverage step by step
        calculations = []
        
        # Step 1: Apply deductible
        amount_after_deductible = max(0, total_cost - deductible)
        deductible_applied = min(total_cost, deductible)
        calculations.append(f"Deductible Applied: ${deductible_applied:,.2f} (${total_cost:,.2f} - ${deductible:,.2f})")
        
        # Step 2: Apply coverage percentage
        insurance_covers = amount_after_deductible * coverage_percent
        calculations.append(f"Insurance Coverage: ${insurance_covers:,.2f} ({coverage_percent:.0%} of ${amount_after_deductible:,.2f})")
        
        # Step 3: Apply copays for consultations
        consultation_treatments = [t for t in treatment_data['treatments'] if t['type'] == 'Consultation']
        total_copays = len(consultation_treatments) * copay
        calculations.append(f"Copays Applied: ${total_copays:,.2f} ({len(consultation_treatments)} consultations × ${copay})")
        
        # Step 4: Calculate patient responsibility
        patient_pays = deductible_applied + total_copays + (amount_after_deductible - insurance_covers)
        
        # Step 5: Apply out-of-pocket maximum
        if out_of_pocket_max > 0 and patient_pays > out_of_pocket_max:
            excess_covered = patient_pays - out_of_pocket_max
            insurance_covers += excess_covered
            patient_pays = out_of_pocket_max
            calculations.append(f"Out-of-Pocket Max Applied: Additional ${excess_covered:,.2f} covered")
        
        # Step 6: Apply coverage limit
        if coverage_limit > 0 and insurance_covers > coverage_limit:
            excess_amount = insurance_covers - coverage_limit
            insurance_covers = coverage_limit
            patient_pays += excess_amount
            calculations.append(f"Coverage Limit Applied: ${excess_amount:,.2f} exceeds limit")
        
        # Determine coverage quality
        coverage_ratio = insurance_covers / total_cost if total_cost > 0 else 0
        
        if coverage_ratio >= 0.9:
            coverage_quality = "Excellent"
        elif coverage_ratio >= 0.75:
            coverage_quality = "Good"
        elif coverage_ratio >= 0.5:
            coverage_quality = "Fair"
        else:
            coverage_quality = "Poor"
        
        # Generate recommendations
        recommendations = []
        
        if patient_pays > total_cost * 0.3:
            recommendations.append("Consider appealing for higher coverage due to high out-of-pocket costs")
        
        if any(t['type'] == 'Emergency' for t in treatment_data['treatments']):
            recommendations.append("Emergency treatments may have different coverage rules - verify with insurance")
        
        if insurance_info['policy_type'] == 'HMO' and any('out-of-network' in t['description'].lower() for t in treatment_data['treatments']):
            recommendations.append("HMO policy may not cover out-of-network treatments - confirm provider network status")
        
        # Identify potential issues
        issues = []
        
        if 'pre-existing' in patient_history.lower() and insurance_info['pre_existing_waiting'] > 0:
            issues.append("Pre-existing conditions may have waiting periods or exclusions")
        
        if total_cost > coverage_limit and coverage_limit > 0:
            issues.append(f"Treatment cost exceeds annual coverage limit of ${coverage_limit:,}")
        
        return {
            'total_treatment_cost': total_cost,
            'insurance_covers': insurance_covers,
            'patient_pays': patient_pays,
            'coverage_percentage': coverage_ratio * 100,
            'coverage_quality': coverage_quality,
            'calculations': calculations,
            'recommendations': recommendations,
            'potential_issues': issues,
            'breakdown': {
                'deductible_applied': deductible_applied,
                'copays': total_copays,
                'insurance_payment': insurance_covers,
                'patient_responsibility': patient_pays
            }
        }
    
    def analyze_insurance_coverage(self, patient_history: str, insurance_text: str, treatment_text: str) -> Dict:
        """
        Main function to analyze insurance coverage for given treatments
        
        Args:
            patient_history (str): Patient's medical history
            insurance_text (str): Insurance policy details
            treatment_text (str): Treatment details and costs
            
        Returns:
            Dict: Comprehensive insurance coverage analysis
        """
        try:
            logger.info("Starting insurance coverage analysis...")
            
            # Step 1: Parse insurance information
            insurance_info = self.parse_insurance_data(insurance_text)
            logger.info(f"Parsed insurance info: {insurance_info['provider']} {insurance_info['policy_type']}")
            
            # Step 2: Parse treatment data
            treatment_data = self.parse_treatment_data(treatment_text)
            logger.info(f"Parsed {treatment_data['treatment_count']} treatments totaling ${treatment_data['total_cost']:,.2f}")
            
            # Step 3: Create analysis prompt
            analysis_prompt = self.create_insurance_analysis_prompt(patient_history, insurance_info, treatment_data)
            logger.info("Created insurance analysis prompt")
            
            # Step 4: Try AI analysis first
            ai_generated_text = ""
            try:
                ai_response = self.call_ibm_watson(analysis_prompt)
                
                if 'results' in ai_response and len(ai_response['results']) > 0:
                    ai_generated_text = ai_response['results'][0].get('generated_text', '').strip()
                
            except Exception as ai_error:
                logger.warning(f"AI analysis failed, proceeding with rule-based analysis: {ai_error}")
            
            # Step 5: Calculate coverage using rule-based logic
            coverage_analysis = self.calculate_coverage_rule_based(insurance_info, treatment_data, patient_history)
            
            # Step 6: Combine AI insights with rule-based analysis
            final_analysis = {
                'success': True,
                'coverage_summary': coverage_analysis,
                'insurance_details': insurance_info,
                'treatment_summary': treatment_data,
                'ai_insights': ai_generated_text if len(ai_generated_text) > 20 else None,
                'metadata': {
                    'analysis_date': datetime.now().isoformat(),
                    'total_treatments': treatment_data['treatment_count'],
                    'model_used': self.IBM_CONFIG['modelIds'][self.IBM_CONFIG['currentModelIndex']],
                    'ai_response_length': len(ai_generated_text)
                }
            }
            
            logger.info("Insurance coverage analysis completed successfully")
            return final_analysis
            
        except Exception as e:
            logger.error(f"Insurance coverage analysis failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

def main():
    """
    Example usage of the Insurance Coverage Analyzer
    """
    # Sample data
    patient_history = """
    Patient: John Smith, Age 45
    Medical History: Type 2 Diabetes (diagnosed 2020), Hypertension (2019)
    Current Medications: Metformin, Lisinopril
    Previous treatments: Regular checkups, blood work, eye exams
    No major surgeries or hospitalizations
    Family History: Father had diabetes, Mother had heart disease
    """
    
    insurance_text = """
    Blue Cross Blue Shield PPO Plan
    Deductible: $2,500 per year
    Copay: $25 for primary care visits
    Coverage Limit: $1,000,000 per year
    Out-of-Pocket Maximum: $8,000 per year
    In-Network Coverage: 80% after deductible
    Out-of-Network Coverage: 60% after deductible
    Prescription Coverage: 75% after $10 copay
    """
    
    treatment_text = """
    March 15, 2024
    Primary Care Consultation - Diabetes follow-up
    Cost: $250
    
    March 15, 2024
    HbA1c Blood Test
    Cost: $85
    
    April 20, 2024
    Endocrinologist Consultation
    Cost: $350
    
    April 20, 2024
    Comprehensive Metabolic Panel
    Cost: $120
    
    May 30, 2024
    Ophthalmologist Visit - Diabetic Eye Exam
    Cost: $180
    
    June 15, 2024
    Prescription Medications (3-month supply)
    Metformin: $45
    Lisinopril: $30
    Total: $75
    """
    
    # Initialize analyzer
    analyzer = InsuranceCoverageAnalyzer()
    
    # Perform analysis
    result = analyzer.analyze_insurance_coverage(patient_history, insurance_text, treatment_text)
    
    # Display results
    if result['success']:
        print("="*60)
        print("INSURANCE COVERAGE ANALYSIS RESULTS")
        print("="*60)
        
        coverage = result['coverage_summary']
        
        print(f"\n💰 COVERAGE SUMMARY:")
        print("-" * 50)
        print(f"Total Treatment Cost: ${coverage['total_treatment_cost']:,.2f}")
        print(f"Insurance Covers: ${coverage['insurance_covers']:,.2f}")
        print(f"Patient Pays: ${coverage['patient_pays']:,.2f}")
        print(f"Coverage Percentage: {coverage['coverage_percentage']:.1f}%")
        print(f"Coverage Quality: {coverage['coverage_quality']}")
        
        print(f"\n📊 COST BREAKDOWN:")
        print("-" * 50)
        breakdown = coverage['breakdown']
        print(f"Deductible Applied: ${breakdown['deductible_applied']:,.2f}")
        print(f"Copays: ${breakdown['copays']:,.2f}")
        print(f"Insurance Payment: ${breakdown['insurance_payment']:,.2f}")
        print(f"Patient Responsibility: ${breakdown['patient_responsibility']:,.2f}")
        
        print(f"\n🔍 CALCULATION DETAILS:")
        print("-" * 50)
        for calc in coverage['calculations']:
            print(f"• {calc}")
        
        if coverage['recommendations']:
            print(f"\n💡 RECOMMENDATIONS:")
            print("-" * 50)
            for i, rec in enumerate(coverage['recommendations'], 1):
                print(f"{i}. {rec}")
        
        if coverage['potential_issues']:
            print(f"\n⚠️ POTENTIAL ISSUES:")
            print("-" * 50)
            for i, issue in enumerate(coverage['potential_issues'], 1):
                print(f"{i}. {issue}")
        
        if result.get('ai_insights'):
            print(f"\n🤖 AI INSIGHTS:")
            print("-" * 50)
            print(result['ai_insights'])
        
        print(f"\n📋 INSURANCE DETAILS:")
        print("-" * 50)
        insurance = result['insurance_details']
        print(f"Provider: {insurance['provider']}")
        print(f"Policy Type: {insurance['policy_type']}")
        print(f"Deductible: ${insurance['deductible']:,}")
        print(f"Out-of-Pocket Max: ${insurance['out_of_pocket_max']:,}")
        
        print(f"\n📊 METADATA:")
        print("-" * 50)
        metadata = result.get('metadata', {})
        for key, value in metadata.items():
            print(f"{key}: {value}")
            
    else:
        print("❌ Analysis failed:")
        print(result.get('error', 'Unknown error'))

if __name__ == "__main__":
    main()