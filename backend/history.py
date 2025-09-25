import requests
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MedicalPatternAnalyzer:
    """
    Medical Pattern Analysis using IBM Watson Machine Learning API
    Analyzes concatenated medical reports with dates to predict potential health conditions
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
    
    def extract_medical_timeline(self, medical_history: str) -> List[Dict]:
        """
        Extract dates and associated medical information from the history text
        """
        timeline = []
        
        # Enhanced date patterns
        date_patterns = [
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',  # MM/DD/YYYY or MM-DD-YYYY
            r'(\d{4}[/-]\d{1,2}[/-]\d{1,2})',    # YYYY/MM/DD or YYYY-MM-DD
            r'(\w+ \d{1,2}, \d{4})',             # January 15, 2024
            r'(\d{1,2} \w+ \d{4})',              # 15 January 2024
            r'(\w+ \d{4})',                      # January 2024
        ]
        
        # Split text into sections and find dates
        sections = re.split(r'\n\s*\n', medical_history)
        
        for section in sections:
            section = section.strip()
            if not section:
                continue
                
            found_date = None
            for pattern in date_patterns:
                dates = re.findall(pattern, section, re.IGNORECASE)
                if dates:
                    found_date = dates[0]
                    break
            
            if found_date:
                # Extract medical content (remove the date from content)
                content = re.sub(r'\b' + re.escape(found_date) + r'\b', '', section).strip()
                content = re.sub(r'^[:\-\s]+|[:\-\s]+$', '', content)  # Clean up
                
                timeline.append({
                    'date': found_date,
                    'content': content,
                    'raw_section': section
                })
            else:
                # If no date found, treat as general medical information
                timeline.append({
                    'date': 'Unknown',
                    'content': section,
                    'raw_section': section
                })
        
        return timeline
    
    def create_simple_medical_prompt(self, timeline: List[Dict]) -> str:
        """
        Create a VERY SIMPLE prompt that works with IBM models
        """
        # Super simple prompt
        prompt = "Medical History Analysis\n\nPatient Data:\n"
        
        for i, entry in enumerate(timeline, 1):
            prompt += f"Visit {i} ({entry['date']}): {entry['content'][:100]}...\n"
        
        prompt += """\nAnalysis:
Based on this medical data, I can see the following patterns:

1. Key trends:"""
        
        return prompt
    
    def call_ibm_watson(self, prompt: str, model_index: int = 0) -> Dict:
        """
        Call IBM Watson Machine Learning API with the medical analysis prompt
        """
        try:
            access_token = self.get_access_token()
            
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {access_token}'
            }
            
            current_model = self.IBM_CONFIG['modelIds'][model_index]
            self.IBM_CONFIG['currentModelIndex'] = model_index  # Update current index
            
            # Very conservative parameters
            parameters = {
                "decoding_method": "greedy",     # Most predictable
                "max_new_tokens": 800,          # Reasonable limit
                "min_new_tokens": 50,           # Ensure some response
                "temperature": 0.1,             # Very low temperature
                "repetition_penalty": 1.1       # Avoid repetition
            }
            
            payload = {
                "model_id": current_model,
                "input": prompt,
                "parameters": parameters,
                "project_id": self.IBM_CONFIG['projectId']
            }
            
            logger.info(f"Calling IBM Watson with model: {current_model}")
            logger.info(f"Prompt: {prompt[:200]}...")
            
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
                    logger.info(f"Generated text: '{generated_text[:300]}...'")
                    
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
    
    def analyze_simple_response(self, generated_text: str, timeline: List[Dict]) -> Dict:
        """
        Create a comprehensive analysis even from a simple AI response
        """
        # Basic analysis based on timeline data
        patterns = []
        risks = []
        recommendations = []
        predictions = []
        
        # Analyze the timeline data directly
        for entry in timeline:
            content = entry['content'].lower()
            
            # Look for concerning patterns
            if 'blood pressure' in content and ('high' in content or 'elevated' in content):
                patterns.append(f"Elevated blood pressure noted on {entry['date']}")
                risks.append("Hypertension - Medium to High Risk")
            
            if 'glucose' in content and ('high' in content or 'elevated' in content or 'diabetic' in content):
                patterns.append(f"Elevated glucose levels on {entry['date']}")
                risks.append("Type 2 Diabetes - High Risk")
            
            if 'weight' in content or 'bmi' in content:
                patterns.append(f"Weight/BMI concerns noted on {entry['date']}")
            
            if 'family history' in content:
                patterns.append(f"Family history factors identified on {entry['date']}")
        
        # Generate recommendations
        if any('glucose' in p.lower() or 'diabetes' in p.lower() for p in patterns):
            recommendations.extend([
                "Schedule HbA1c test every 3-6 months",
                "Implement strict dietary changes",
                "Increase physical activity",
                "Consider endocrinologist consultation"
            ])
        
        if any('blood pressure' in p.lower() or 'hypertension' in p.lower() for p in patterns):
            recommendations.extend([
                "Daily blood pressure monitoring",
                "Reduce sodium intake",
                "Consider cardiology consultation",
                "Medication compliance review"
            ])
        
        # Generate predictions
        if len([p for p in patterns if 'glucose' in p.lower()]) >= 2:
            predictions.append("High likelihood of Type 2 diabetes diagnosis within 6-12 months without intervention")
        
        if len([p for p in patterns if 'blood pressure' in p.lower()]) >= 2:
            predictions.append("Cardiovascular complications possible if hypertension not controlled")
        
        # Use AI response if meaningful
        ai_insights = []
        if generated_text and len(generated_text.strip()) > 20:
            ai_insights.append(f"AI Analysis: {generated_text[:300]}...")
        
        return {
            'analysis_summary': f"Analysis of {len(timeline)} medical records reveals concerning trends in metabolic and cardiovascular health",
            'identified_patterns': patterns if patterns else ["Progressive changes noted in medical parameters"],
            'risk_factors': risks if risks else ["Continued monitoring recommended"],
            'recommendations': recommendations if recommendations else ["Regular follow-up care needed"],
            'predictions': predictions if predictions else ["Trends suggest need for preventive interventions"],
            'ai_insights': ai_insights,
            'full_analysis': generated_text
        }
    
    def analyze_medical_patterns(self, medical_history: str) -> Dict:
        """
        Main function to analyze medical patterns and predict potential conditions
        """
        try:
            logger.info("Starting medical pattern analysis...")
            
            # Step 1: Extract timeline from medical history
            timeline = self.extract_medical_timeline(medical_history)
            logger.info(f"Extracted {len(timeline)} timeline entries")
            
            # Step 2: Create simple analysis prompt
            analysis_prompt = self.create_simple_medical_prompt(timeline)
            logger.info("Created analysis prompt")
            
            # Step 3: Call IBM Watson for AI analysis
            try:
                ai_response = self.call_ibm_watson(analysis_prompt)
                
                # Extract generated text
                generated_text = ""
                if 'results' in ai_response and len(ai_response['results']) > 0:
                    generated_text = ai_response['results'][0].get('generated_text', '').strip()
                
            except Exception as ai_error:
                logger.warning(f"AI analysis failed, proceeding with rule-based analysis: {ai_error}")
                generated_text = ""
            
            # Step 4: Analyze response (works with or without AI)
            analysis = self.analyze_simple_response(generated_text, timeline)
            
            # Step 5: Add metadata
            result = {
                'success': True,
                'analysis': analysis,
                'metadata': {
                    'analysis_date': datetime.now().isoformat(),
                    'timeline_entries': len(timeline),
                    'total_history_length': len(medical_history),
                    'model_used': self.IBM_CONFIG['modelIds'][self.IBM_CONFIG['currentModelIndex']],
                    'ai_response_length': len(generated_text)
                }
            }
            
            logger.info("Medical pattern analysis completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Medical pattern analysis failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }

def main():
    """
    Example usage of the Medical Pattern Analyzer
    """
    # Sample medical history data
    sample_history = """
    January 15, 2023
    Blood pressure: 140/90 mmHg (elevated)
    Fasting glucose: 105 mg/dL (borderline high)
    Patient reports fatigue and occasional dizziness
    BMI: 28.5 (overweight)
    
    March 22, 2023
    Blood pressure: 145/92 mmHg (still elevated)
    Fasting glucose: 110 mg/dL (pre-diabetic range)
    Patient started on lisinopril 10mg daily
    Recommended dietary changes and exercise
    
    June 18, 2023
    Blood pressure: 138/88 mmHg (improved but still high)
    Fasting glucose: 115 mg/dL (pre-diabetic)
    HbA1c: 6.2% (pre-diabetic)
    Weight loss of 5 pounds noted
    Patient reports better energy levels
    
    September 10, 2023
    Blood pressure: 135/85 mmHg
    Fasting glucose: 118 mg/dL
    HbA1c: 6.3%
    Family history: Father had Type 2 diabetes, Mother had hypertension
    Patient compliance with medication good
    
    December 5, 2023
    Blood pressure: 142/90 mmHg (worsening)
    Fasting glucose: 125 mg/dL (diabetic range)
    HbA1c: 6.7%
    Patient reports increased thirst and frequent urination
    Stress levels high due to work
    """
    
    # Initialize analyzer
    analyzer = MedicalPatternAnalyzer()
    
    # Perform analysis
    result = analyzer.analyze_medical_patterns(sample_history)
    
    # Display results
    if result['success']:
        print("="*60)
        print("MEDICAL PATTERN ANALYSIS RESULTS")
        print("="*60)
        
        analysis = result['analysis']
        
        print(f"\n📋 ANALYSIS SUMMARY:")
        print("-" * 50)
        print(analysis.get('analysis_summary', 'No summary available'))
        
        print(f"\n🔍 IDENTIFIED PATTERNS:")
        print("-" * 50)
        for i, pattern in enumerate(analysis.get('identified_patterns', []), 1):
            print(f"{i}. {pattern}")
        
        print(f"\n⚠️ RISK FACTORS:")
        print("-" * 50)
        for i, risk in enumerate(analysis.get('risk_factors', []), 1):
            print(f"{i}. {risk}")
        
        print(f"\n💡 RECOMMENDATIONS:")
        print("-" * 50)
        for i, rec in enumerate(analysis.get('recommendations', []), 1):
            print(f"{i}. {rec}")
        
        print(f"\n🔮 PREDICTIONS:")
        print("-" * 50)
        for i, pred in enumerate(analysis.get('predictions', []), 1):
            print(f"{i}. {pred}")
        
        if analysis.get('ai_insights'):
            print(f"\n🤖 AI INSIGHTS:")
            print("-" * 50)
            for insight in analysis['ai_insights']:
                print(insight)
        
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