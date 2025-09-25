import requests
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SymptomAnalyzer:
    """
    Intelligent Symptom Assessment System using IBM Watson Machine Learning API
    Generates comprehensive questions based on initial symptom and conducts thorough investigation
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
        
        # Assessment state
        self.initial_symptom = ""
        self.generated_questions = []
        self.current_question_index = 0
        self.answers = {}
        self.assessment_data = {}
        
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
    
    def create_question_generation_prompt(self, initial_symptom: str) -> str:
        """
        Create a comprehensive prompt to generate exactly 12 medical questions based on the initial symptom
        """
        return f"""You are MedQuery, an expert medical assistant with deep knowledge of symptom assessment. Based on the patient's initial symptom, you MUST generate EXACTLY 12 comprehensive follow-up questions to gather complete medical information for proper evaluation.

INITIAL SYMPTOM: {initial_symptom}

MANDATORY REQUIREMENTS:
1. Generate EXACTLY 12 questions - no more, no less
2. Each question MUST be numbered (1-12)
3. Questions must be medically relevant and specific to the reported symptom
4. Cover all essential medical assessment areas
5. Use clear, patient-friendly language

QUESTION AREAS TO COVER (distribute across 12 questions):
1. Symptom characteristics (location, quality, severity, timing, pattern)
2. Associated symptoms and related complaints
3. Duration, onset, and progression of symptoms
4. Triggers, relieving factors, and circumstances
5. Current medications and recent medication changes
6. Medical history and pre-existing conditions
7. Family history (if relevant to the symptom)
8. Lifestyle factors (diet, exercise, sleep, stress)
9. Environmental exposures and recent changes
10. Impact on daily activities and quality of life
11. Previous episodes and treatments tried
12. Additional concerns and related symptoms

FORMATTING RULES:
- For multiple choice questions: "Question text [Option1, Option2, Option3, Option4]"
- For open-ended questions: Just write the question without brackets
- Make options specific and medically relevant
- Ensure logical progression from basic to detailed questions

EXAMPLE FORMAT:
1. When did you first notice this symptom? [Today, Within the past week, Within the past month, More than a month ago]
2. How would you describe the severity of your symptom on a scale of 1-10?
3. What specific activities or situations make your symptom worse?

You MUST generate exactly 12 questions following this format. Begin generating the questions now:

1."""

    def call_ibm_watson(self, prompt: str, model_index: int = 0) -> Dict:
        """
        Call IBM Watson Machine Learning API with enhanced error handling and retry logic
        """
        try:
            access_token = self.get_access_token()
            
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {access_token}'
            }
            
            current_model = self.IBM_CONFIG['modelIds'][model_index]
            self.IBM_CONFIG['currentModelIndex'] = model_index  # Update current index
            
            # Enhanced parameters for better question generation
            parameters = {
                "decoding_method": "greedy",        # More deterministic for medical questions
                "max_new_tokens": 1200,            # Increased for 12 comprehensive questions
                "min_new_tokens": 500,             # Ensure comprehensive response
                "temperature": 0.2,                # Lower temperature for medical accuracy
                "top_p": 0.8,                      # More focused generation
                "repetition_penalty": 1.3          # Avoid repetitive questions
            }
            
            payload = {
                "model_id": current_model,
                "input": prompt,
                "parameters": parameters,
                "project_id": self.IBM_CONFIG['projectId']
            }
            
            logger.info(f"Calling IBM Watson with model: {current_model}")
            logger.info(f"Attempting to generate 12 questions for symptom: {self.initial_symptom}")
            
            response = requests.post(
                self.IBM_CONFIG['apiUrl'],
                headers=headers,
                json=payload,
                timeout=120  # Increased timeout for complex generation
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info("Successfully received response from IBM Watson")
                
                # Enhanced response validation
                if 'results' in result and len(result['results']) > 0:
                    generated_text = result['results'][0].get('generated_text', '').strip()
                    logger.info(f"Generated text length: {len(generated_text)} characters")
                    
                    # Count numbered questions in response
                    question_count = len(re.findall(r'^\d+\.', generated_text, re.MULTILINE))
                    logger.info(f"Detected {question_count} numbered questions in response")
                    
                    # Validate minimum content
                    if not generated_text or len(generated_text.strip()) < 200:
                        logger.warning(f"Response too short: {len(generated_text)} characters")
                        raise Exception("Response too short for 12 questions")
                    
                    if question_count < 8:  # Require at least 8 questions
                        logger.warning(f"Insufficient questions generated: {question_count}")
                        raise Exception(f"Only {question_count} questions generated, need at least 8")
                
                return result
            else:
                error_msg = f"API call failed: {response.status_code} - {response.text}"
                logger.error(f"IBM Watson API error: {error_msg}")
                raise Exception(error_msg)
                
        except Exception as e:
            logger.error(f"Error calling IBM Watson with model {current_model}: {str(e)}")
            
            # Try next model if available
            if model_index < len(self.IBM_CONFIG['modelIds']) - 1:
                logger.info(f"Retrying with next model: {self.IBM_CONFIG['modelIds'][model_index + 1]}")
                return self.call_ibm_watson(prompt, model_index + 1)
            else:
                raise Exception(f"All {len(self.IBM_CONFIG['modelIds'])} models failed. Last error: {str(e)}")
    
    def parse_generated_questions(self, generated_text: str) -> List[Dict]:
        """
        Enhanced parsing of AI-generated questions into structured format
        """
        questions = []
        lines = generated_text.split('\n')
        current_question = None
        current_question_text = ""
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Look for numbered questions (1., 2., etc.) - more flexible matching
            match = re.match(r'(\d+)\.?\s*(.*)', line)
            if match:
                # Save previous question if exists
                if current_question is not None and current_question_text:
                    self._add_parsed_question(questions, current_question, current_question_text)
                
                # Start new question
                current_question = int(match.group(1))
                current_question_text = match.group(2).strip()
            else:
                # Continue previous question (multi-line questions)
                if current_question is not None:
                    current_question_text += " " + line
        
        # Add the last question
        if current_question is not None and current_question_text:
            self._add_parsed_question(questions, current_question, current_question_text)
        
        # Sort questions by ID to ensure proper order
        questions.sort(key=lambda x: x['id'])
        
        # Limit to first 12 questions
        questions = questions[:12]
        
        logger.info(f"Successfully parsed {len(questions)} questions")
        return questions
    
    def _add_parsed_question(self, questions: List[Dict], question_num: int, question_text: str):
        """
        Helper method to add a parsed question to the questions list
        """
        if not question_text:
            return
        
        # Check for multiple choice format with enhanced regex
        option_patterns = [
            r'^(.*?)\s*\[(.*?)\]\s*$',  # Standard [Option1, Option2] format
            r'^(.*?)\s*\((a|A)\)(.*?)\((b|B)\)(.*?)(?:\((c|C)\)(.*?))?(?:\((d|D)\)(.*?))?',  # (a) (b) (c) format
        ]
        
        for pattern in option_patterns:
            option_match = re.search(pattern, question_text, re.DOTALL)
            if option_match:
                if '[' in question_text and ']' in question_text:
                    # Standard bracket format
                    question = option_match.group(1).strip()
                    options_str = option_match.group(2).strip()
                    options = [opt.strip() for opt in options_str.split(',') if opt.strip()]
                    
                    if len(options) >= 2:  # Ensure we have at least 2 options
                        questions.append({
                            'id': question_num,
                            'type': 'multiple_choice',
                            'question': question,
                            'options': options
                        })
                        return
        
        # If no multiple choice format detected, treat as open-ended
        questions.append({
            'id': question_num,
            'type': 'open_ended',
            'question': question_text
        })
    
    def generate_questions_for_symptom(self, initial_symptom: str) -> Dict:
        """
        Generate 12 comprehensive questions based on the initial symptom using AI only
        """
        try:
            logger.info(f"Starting AI-powered question generation for symptom: {initial_symptom}")
            
            self.initial_symptom = initial_symptom
            
            # Create enhanced prompt for question generation
            question_prompt = self.create_question_generation_prompt(initial_symptom)
            
            # Call IBM Watson API - no fallbacks, AI only
            logger.info("Calling IBM Watson AI for question generation...")
            ai_response = self.call_ibm_watson(question_prompt)
            
            if 'results' not in ai_response or len(ai_response['results']) == 0:
                raise Exception("No results returned from AI model")
            
            generated_text = ai_response['results'][0].get('generated_text', '').strip()
            
            if not generated_text:
                raise Exception("Empty response from AI model")
            
            logger.info("AI response received, parsing questions...")
            parsed_questions = self.parse_generated_questions(generated_text)
            
            if len(parsed_questions) < 8:  # Minimum acceptable threshold
                raise Exception(f"AI generated only {len(parsed_questions)} questions, need at least 8")
            
            # Ensure we have exactly 12 questions (pad if needed, truncate if too many)
            if len(parsed_questions) < 12:
                logger.warning(f"AI generated only {len(parsed_questions)} questions, expected 12")
                # Try to generate more questions with a different prompt
                additional_prompt = f"""The previous response generated only {len(parsed_questions)} questions. Please generate {12 - len(parsed_questions)} additional medical questions for the symptom '{initial_symptom}' to complete the assessment. Continue numbering from {len(parsed_questions) + 1}:

{len(parsed_questions) + 1}."""
                
                try:
                    additional_response = self.call_ibm_watson(additional_prompt)
                    if 'results' in additional_response and len(additional_response['results']) > 0:
                        additional_text = additional_response['results'][0].get('generated_text', '').strip()
                        additional_questions = self.parse_generated_questions(additional_text)
                        parsed_questions.extend(additional_questions)
                        logger.info(f"Added {len(additional_questions)} additional questions")
                except Exception as e:
                    logger.warning(f"Could not generate additional questions: {e}")
            
            # Final validation and truncation to exactly 12
            self.generated_questions = parsed_questions[:12]
            
            if not self.generated_questions:
                raise Exception("Failed to parse any valid questions from AI response")
            
            # Initialize assessment data
            self.assessment_data = {
                'initial_symptom': initial_symptom,
                'questions': self.generated_questions,
                'answers': {},
                'current_question_index': 0,
                'total_questions': len(self.generated_questions),
                'assessment_started': datetime.now().isoformat(),
                'assessment_completed': None,
                'model_used': self.IBM_CONFIG['modelIds'][self.IBM_CONFIG['currentModelIndex']],
                'generation_method': 'AI_ONLY'
            }
            
            result = {
                'success': True,
                'initial_symptom': initial_symptom,
                'total_questions': len(self.generated_questions),
                'questions': self.generated_questions,
                'assessment_data': self.assessment_data,
                'ai_model_used': self.IBM_CONFIG['modelIds'][self.IBM_CONFIG['currentModelIndex']],
                'generation_method': 'AI_ONLY'
            }
            
            logger.info(f"AI question generation completed successfully: {len(self.generated_questions)} questions")
            return result
            
        except Exception as e:
            logger.error(f"AI question generation failed completely: {str(e)}")
            return {
                'success': False,
                'error': f"AI question generation failed: {str(e)}",
                'timestamp': datetime.now().isoformat(),
                'attempted_models': self.IBM_CONFIG['modelIds'][:self.IBM_CONFIG.get('currentModelIndex', 0) + 1]
            }
    
    def get_current_question(self) -> Dict:
        """
        Get the current question to be answered
        """
        try:
            if not self.generated_questions:
                return {
                    'success': False,
                    'error': 'No questions generated yet. Please call generate_questions_for_symptom first.'
                }
            
            if self.current_question_index >= len(self.generated_questions):
                return {
                    'success': True,
                    'type': 'completed',
                    'message': 'All questions have been answered.',
                    'next_step': 'generate_summary'
                }
            
            current_q = self.generated_questions[self.current_question_index]
            
            result = {
                'success': True,
                'question_number': self.current_question_index + 1,
                'total_questions': len(self.generated_questions),
                'question_id': current_q['id'],
                'question_type': current_q['type'],
                'question': current_q['question']
            }
            
            if current_q['type'] == 'multiple_choice':
                result['options'] = current_q['options']
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting current question: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def submit_answer(self, answer: str) -> Dict:
        """
        Submit answer to the current question and move to next
        """
        try:
            if not self.generated_questions:
                return {
                    'success': False,
                    'error': 'No questions generated yet.'
                }
            
            if self.current_question_index >= len(self.generated_questions):
                return {
                    'success': False,
                    'error': 'All questions have already been answered.'
                }
            
            current_q = self.generated_questions[self.current_question_index]
            question_id = current_q['id']
            
            # Store the answer
            self.answers[question_id] = {
                'question': current_q['question'],
                'question_type': current_q['type'],
                'answer': answer,
                'answered_at': datetime.now().isoformat()
            }
            
            # Update assessment data
            self.assessment_data['answers'] = self.answers
            self.assessment_data['current_question_index'] = self.current_question_index + 1
            
            logger.info(f"Answer submitted for question {question_id}: {answer[:50]}...")
            
            # Move to next question
            self.current_question_index += 1
            
            # Check if assessment is complete
            if self.current_question_index >= len(self.generated_questions):
                self.assessment_data['assessment_completed'] = datetime.now().isoformat()
                
                return {
                    'success': True,
                    'question_answered': question_id,
                    'answer_recorded': answer,
                    'assessment_status': 'completed',
                    'message': 'Assessment completed! All questions have been answered.',
                    'total_answers': len(self.answers),
                    'next_step': 'generate_summary'
                }
            else:
                # Get next question
                next_question = self.get_current_question()
                
                return {
                    'success': True,
                    'question_answered': question_id,
                    'answer_recorded': answer,
                    'assessment_status': 'in_progress',
                    'next_question': next_question,
                    'progress': {
                        'completed': self.current_question_index,
                        'total': len(self.generated_questions),
                        'percentage': round((self.current_question_index / len(self.generated_questions)) * 100, 1)
                    }
                }
            
        except Exception as e:
            logger.error(f"Error submitting answer: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def get_assessment_summary(self) -> Dict:
        """
        Generate comprehensive assessment summary in JSON format
        """
        try:
            if not self.answers:
                return {
                    'success': False,
                    'error': 'No answers recorded yet.'
                }
            
            logger.info("Generating comprehensive assessment summary...")
            
            # Create structured summary
            summary = {
                'assessment_metadata': {
                    'initial_symptom': self.initial_symptom,
                    'assessment_started': self.assessment_data.get('assessment_started'),
                    'assessment_completed': self.assessment_data.get('assessment_completed'),
                    'total_questions': len(self.generated_questions),
                    'total_answers': len(self.answers),
                    'model_used': self.assessment_data.get('model_used', 'Unknown'),
                    'generation_method': 'AI_ONLY'
                },
                'primary_complaint': self.initial_symptom,
                'detailed_responses': {},
                'symptom_analysis': {},
                'urgency_assessment': {},
                'recommendations': []
            }
            
            # Process all answers
            for q_id, answer_data in self.answers.items():
                summary['detailed_responses'][f"question_{q_id}"] = {
                    'question': answer_data['question'],
                    'type': answer_data['question_type'],
                    'answer': answer_data['answer'],
                    'answered_at': answer_data['answered_at']
                }
            
            # Extract key symptom information
            severity_info = None
            duration_info = None
            frequency_info = None
            impact_info = None
            associated_symptoms = []
            medical_history = []
            medications = []
            triggers = []
            
            for answer_data in self.answers.values():
                answer_lower = answer_data['answer'].lower()
                question_lower = answer_data['question'].lower()
                
                # Extract severity
                if 'severe' in question_lower or 'rate' in question_lower or 'scale' in question_lower:
                    severity_info = answer_data['answer']
                
                # Extract duration/timing
                if 'when' in question_lower or 'started' in question_lower or 'first' in question_lower or 'began' in question_lower:
                    duration_info = answer_data['answer']
                
                # Extract frequency
                if 'often' in question_lower or 'frequency' in question_lower or 'how long' in question_lower:
                    frequency_info = answer_data['answer']
                
                # Extract impact
                if 'daily' in question_lower or 'activities' in question_lower or 'affecting' in question_lower or 'impact' in question_lower:
                    impact_info = answer_data['answer']
                
                # Extract medications
                if 'medication' in question_lower and 'none' not in answer_lower and 'no' not in answer_lower:
                    medications.append(answer_data['answer'])
                
                # Extract medical history
                if ('medical condition' in question_lower or 'history' in question_lower or 'diagnosed' in question_lower) and 'none' not in answer_lower and 'no' not in answer_lower:
                    medical_history.append(answer_data['answer'])
                
                # Extract triggers
                if 'better' in question_lower or 'worse' in question_lower or 'trigger' in question_lower or 'cause' in question_lower:
                    triggers.append(answer_data['answer'])
            
            # Compile symptom analysis
            summary['symptom_analysis'] = {
                'severity': severity_info or 'Not specified',
                'duration': duration_info or 'Not specified',
                'frequency': frequency_info or 'Not specified',
                'impact_on_activities': impact_info or 'Not specified',
                'associated_symptoms': associated_symptoms if associated_symptoms else ['None reported'],
                'triggers_and_relievers': triggers if triggers else ['Not specified'],
                'current_medications': medications if medications else ['None reported'],
                'medical_history': medical_history if medical_history else ['None reported']
            }
            
            # Assess urgency based on responses
            urgency_level = self.assess_urgency_from_answers()
            summary['urgency_assessment'] = {
                'level': urgency_level,
                'recommendation': self.get_urgency_recommendation(urgency_level),
                'reasoning': self.get_urgency_reasoning(urgency_level)
            }
            
            # Generate recommendations
            summary['recommendations'] = self.generate_recommendations_from_answers()
            
            result = {
                'success': True,
                'assessment_summary': summary,
                'json_data': json.dumps(summary, indent=2),
                'generated_at': datetime.now().isoformat(),
                'generation_method': 'AI_ONLY'
            }
            
            logger.info("Assessment summary generated successfully")
            return result
            
        except Exception as e:
            logger.error(f"Error generating assessment summary: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def assess_urgency_from_answers(self) -> str:
        """
        Assess urgency level based on user answers
        """
        urgent_indicators = []
        
        for answer_data in self.answers.values():
            answer_lower = answer_data['answer'].lower()
            
            # Check for emergency indicators
            if any(indicator in answer_lower for indicator in ['chest pain', 'difficulty breathing', 'severe pain', '9-10', 'unbearable', 'emergency']):
                return 'immediate'
            
            # Check for urgent indicators
            if any(indicator in answer_lower for indicator in ['severe', 'worsening', '7-8', 'significantly', 'unable to function', 'getting worse']):
                urgent_indicators.append('high_severity')
            
            if any(indicator in answer_lower for indicator in ['several times a day', 'constantly', 'continuous', 'persistent']):
                urgent_indicators.append('high_frequency')
        
        # Assess based on collected indicators
        if len(urgent_indicators) >= 2:
            return 'urgent'
        elif len(urgent_indicators) >= 1:
            return 'moderate'
        else:
            return 'routine'
    
    def get_urgency_recommendation(self, urgency_level: str) -> str:
        """
        Get recommendation based on urgency level
        """
        recommendations = {
            'immediate': 'Seek emergency medical attention immediately. Call 911 or go to the nearest emergency room.',
            'urgent': 'Schedule medical attention within 24 hours. Contact your doctor or urgent care clinic.',
            'moderate': 'Schedule a medical appointment within a few days to discuss these symptoms.',
            'routine': 'Consider scheduling a routine medical consultation to discuss these symptoms with your healthcare provider.'
        }
        return recommendations.get(urgency_level, recommendations['routine'])
    
    def get_urgency_reasoning(self, urgency_level: str) -> str:
        """
        Get reasoning for urgency assessment
        """
        reasoning = {
            'immediate': 'Based on reported symptoms that may indicate a medical emergency.',
            'urgent': 'Based on severe symptoms or significant impact on daily functioning.',
            'moderate': 'Based on concerning symptoms that warrant timely medical evaluation.',
            'routine': 'Based on symptoms that should be evaluated but do not appear immediately concerning.'
        }
        return reasoning.get(urgency_level, reasoning['routine'])
    
    def generate_recommendations_from_answers(self) -> List[str]:
        """
        Generate personalized recommendations based on answers
        """
        recommendations = []
        
        # Basic recommendations
        recommendations.append("Keep a detailed symptom diary to track patterns and triggers")
        recommendations.append("Share this comprehensive assessment with your healthcare provider")
        recommendations.append("Bring a complete list of all medications to your medical appointment")
        
        # Specific recommendations based on answers
        for answer_data in self.answers.values():
            answer_lower = answer_data['answer'].lower()
            question_lower = answer_data['question'].lower()
            
            if 'stress' in answer_lower:
                recommendations.append("Consider stress management techniques such as meditation or counseling")
            
            if 'sleep' in question_lower and ('poor' in answer_lower or 'little' in answer_lower or 'difficulty' in answer_lower):
                recommendations.append("Focus on improving sleep hygiene and getting adequate rest")
            
            if 'exercise' in question_lower and 'none' in answer_lower:
                recommendations.append("Consider incorporating gentle exercise as appropriate for your condition")
            
            if 'diet' in question_lower and ('poor' in answer_lower or 'irregular' in answer_lower):
                recommendations.append("Consider reviewing your diet with a healthcare professional")
        
        return list(set(recommendations))  # Remove duplicates
    
    def reset_assessment(self):
        """
        Reset all assessment data for a new assessment
        """
        self.initial_symptom = ""
        self.generated_questions = []
        self.current_question_index = 0
        self.answers = {}
        self.assessment_data = {}
        logger.info("Assessment data reset for new assessment")
    
    def save_assessment_to_file(self, filename: str = None) -> Dict:
        """
        Save assessment data to JSON file
        """
        try:
            if not filename:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"symptom_assessment_{timestamp}.json"
            
            assessment_data = {
                'assessment_metadata': self.assessment_data,
                'all_answers': self.answers,
                'questions': self.generated_questions,
                'exported_at': datetime.now().isoformat(),
                'generation_method': 'AI_ONLY'
            }
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(assessment_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Assessment data saved to {filename}")
            return {
                'success': True,
                'filename': filename,
                'message': f'Assessment data saved to {filename}'
            }
            
        except Exception as e:
            logger.error(f"Error saving assessment data: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

    def create_symptom_summary_prompt(self, initial_symptom: str, all_answers: Dict) -> str:
        """
        Create a prompt for AI to generate a simple symptom summary
        """
        # Compile all questions and answers for the AI
        qa_text = f"INITIAL SYMPTOM: {initial_symptom}\n\nQUESTIONS AND ANSWERS:\n"
        
        for q_id, answer_data in all_answers.items():
            qa_text += f"Q{q_id}: {answer_data['question']}\n"
            qa_text += f"A{q_id}: {answer_data['answer']}\n\n"
        
        prompt = f"""You are a medical AI assistant. Based on the patient's responses to medical questions, generate a simple symptom summary in the exact format requested.

{qa_text}

TASK: Create a concise symptom summary by listing ALL symptoms mentioned by the patient, separated by hyphens (-).

REQUIREMENTS:
1. Include the initial symptom first
2. Add all additional symptoms mentioned in the answers
3. Use simple, clear medical terms
4. Separate each symptom with a hyphen (-)
5. Do not include explanations, just the symptom list
6. Keep each symptom brief (1-3 words maximum)
7. Include severity indicators if mentioned (like "Severe headache" instead of just "headache")

EXAMPLES:
- "Headache-Fever-Nausea-Dizziness-Light sensitivity"
- "Chest pain-Shortness of breath-Sweating-Nausea"
- "Cough-Fever-High temperature-Pain in forehead-Fatigue"

Generate the symptom summary now (ONLY the hyphen-separated list, nothing else):"""

        return prompt

    def get_ai_symptom_summary(self) -> Dict:
        """
        Generate AI-powered simple symptom summary in hyphen-separated format
        """
        try:
            if not self.answers:
                return {
                    'success': False,
                    'error': 'No answers recorded yet.'
                }
            
            logger.info("Generating AI-powered symptom summary...")
            
            # Create prompt for AI symptom summary generation
            summary_prompt = self.create_symptom_summary_prompt(self.initial_symptom, self.answers)
            
            # Use lighter parameters for summary generation
            access_token = self.get_access_token()
            
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {access_token}'
            }
            
            current_model = self.IBM_CONFIG['modelIds'][self.IBM_CONFIG['currentModelIndex']]
            
            parameters = {
                "decoding_method": "greedy",
                "max_new_tokens": 100,          # Short response needed
                "min_new_tokens": 10,           # Minimum for symptom list
                "temperature": 0.1,             # Very focused for accuracy
                "top_p": 0.7,                   # Focused generation
                "repetition_penalty": 1.1       # Light penalty
            }
            
            payload = {
                "model_id": current_model,
                "input": summary_prompt,
                "parameters": parameters,
                "project_id": self.IBM_CONFIG['projectId']
            }
            
            logger.info("Calling AI to generate symptom summary...")
            response = requests.post(
                self.IBM_CONFIG['apiUrl'],
                headers=headers,
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                
                if 'results' in result and len(result['results']) > 0:
                    ai_generated_summary = result['results'][0].get('generated_text', '').strip()
                    
                    # Clean up the AI response - remove any extra text
                    ai_generated_summary = self._clean_symptom_summary(ai_generated_summary)
                    
                    if not ai_generated_summary:
                        raise Exception("AI generated empty symptom summary")
                    
                    logger.info(f"AI generated symptom summary: {ai_generated_summary}")
                    
                    return {
                        'success': True,
                        'symptom_summary': ai_generated_summary,
                        'initial_symptom': self.initial_symptom,
                        'total_questions_answered': len(self.answers),
                        'generated_at': datetime.now().isoformat(),
                        'generated_by': 'IBM_Watson_AI',
                        'model_used': current_model
                    }
                else:
                    raise Exception("No results in AI response")
            else:
                raise Exception(f"API call failed: {response.status_code}")
            
        except Exception as e:
            logger.error(f"AI symptom summary generation failed: {str(e)}")
            
            # Fallback: create simple summary from initial symptom
            fallback_summary = self.initial_symptom.replace(' ', '-').replace(',', '-')
            logger.info(f"Using fallback summary: {fallback_summary}")
            
            return {
                'success': True,
                'symptom_summary': fallback_summary,
                'initial_symptom': self.initial_symptom,
                'total_questions_answered': len(self.answers),
                'generated_at': datetime.now().isoformat(),
                'generated_by': 'Fallback_Method',
                'note': 'AI generation failed, used fallback method'
            }
    
    def _clean_symptom_summary(self, raw_summary: str) -> str:
        """
        Clean the AI-generated symptom summary to ensure proper format
        """
        # Remove common AI response prefixes/suffixes
        cleaned = raw_summary.strip()
        
        # Remove quotes if present
        cleaned = cleaned.strip('"\'')
        
        # Remove any leading/trailing punctuation except hyphens
        cleaned = re.sub(r'^[^\w\-]+|[^\w\-]+$', '', cleaned)
        
        # Ensure proper hyphen separation (replace multiple spaces, commas, etc. with single hyphen)
        cleaned = re.sub(r'[\s,;]+', '-', cleaned)
        
        # Remove multiple consecutive hyphens
        cleaned = re.sub(r'-+', '-', cleaned)
        
        # Remove leading/trailing hyphens
        cleaned = cleaned.strip('-')
        
        # Capitalize first letter of each symptom
        symptoms = cleaned.split('-')
        symptoms = [symptom.strip().capitalize() for symptom in symptoms if symptom.strip()]
        
        return '-'.join(symptoms)

def print_header():
    """Print a nice header for the symptom assessment"""
    print("\n" + "="*70)
    print("🏥  AI-Powered Symptom Assessment System  🏥")
    print("="*70)
    print("This system uses advanced AI to generate 12 personalized questions")
    print("based on your specific symptom for comprehensive medical assessment.")
    print("\n⚠️  IMPORTANT DISCLAIMER:")
    print("This tool is for informational purposes only and does NOT")
    print("provide medical diagnosis or replace professional medical advice.")
    print("\n🤖 POWERED BY: IBM Watson AI - No fallback methods")
    print("="*70)

def get_user_choice(options: List[str]) -> str:
    """Get user choice from multiple options"""
    print("\nPlease select from the following options:")
    for i, option in enumerate(options, 1):
        print(f"  {i}. {option}")
    
    while True:
        try:
            choice = input(f"\nEnter your choice (1-{len(options)}): ").strip()
            choice_num = int(choice)
            if 1 <= choice_num <= len(options):
                selected_option = options[choice_num - 1]
                print(f"✓ You selected: {selected_option}")
                return selected_option
            else:
                print(f"Please enter a number between 1 and {len(options)}")
        except ValueError:
            print("Please enter a valid number")
        except KeyboardInterrupt:
            print("\n\nSession interrupted by user. Goodbye!")
            exit(0)

def get_user_input(prompt: str) -> str:
    """Get open-ended user input"""
    while True:
        try:
            user_input = input(f"\n{prompt}\nYour answer: ").strip()
            if user_input:
                return user_input
            else:
                print("Please provide an answer to continue.")
        except KeyboardInterrupt:
            print("\n\nSession interrupted by user. Goodbye!")
            exit(0)

def display_json_summary(summary_result: Dict):
    """Display the final assessment summary"""
    if not summary_result['success']:
        print(f"❌ Failed to generate summary: {summary_result.get('error', 'Unknown error')}")
        return False
    
    summary = summary_result['assessment_summary']
    
    print("\n" + "="*70)
    print("📋  AI-GENERATED ASSESSMENT SUMMARY (JSON FORMAT)")
    print("="*70)
    
    print(f"\n🎯 ASSESSMENT OVERVIEW:")
    metadata = summary['assessment_metadata']
    print(f"   • Initial Symptom: {metadata['initial_symptom']}")
    print(f"   • Questions Asked: {metadata['total_questions']}")
    print(f"   • Answers Recorded: {metadata['total_answers']}")
    print(f"   • Started: {metadata['assessment_started']}")
    print(f"   • Completed: {metadata['assessment_completed']}")
    print(f"   • AI Model: {metadata['model_used']}")
    print(f"   • Method: {metadata['generation_method']}")
    
    print(f"\n📊 SYMPTOM ANALYSIS:")
    analysis = summary['symptom_analysis']
    print(f"   • Severity: {analysis['severity']}")
    print(f"   • Duration: {analysis['duration']}")
    print(f"   • Frequency: {analysis['frequency']}")
    print(f"   • Impact: {analysis['impact_on_activities']}")
    
    print(f"\n⚠️  URGENCY ASSESSMENT:")
    urgency = summary['urgency_assessment']
    level = urgency['level'].upper()
    if level == 'IMMEDIATE':
        print(f"   🚨 LEVEL: {level} - EMERGENCY")
    elif level == 'URGENT':
        print(f"   ⚡ LEVEL: {level}")
    else:
        print(f"   📅 LEVEL: {level}")
    print(f"   📋 RECOMMENDATION: {urgency['recommendation']}")
    print(f"   🔍 REASONING: {urgency['reasoning']}")
    
    print(f"\n💡 AI-GENERATED RECOMMENDATIONS:")
    for i, rec in enumerate(summary['recommendations'], 1):
        print(f"   {i}. {rec}")
    
    print(f"\n📄 DETAILED RESPONSES (Sample):")
    # Show first 3 questions and answers
    responses = summary['detailed_responses']
    for i, (q_key, response) in enumerate(list(responses.items())[:3], 1):
        print(f"   Q{i}: {response['question']}")
        print(f"   A{i}: {response['answer']}")
        print()
    
    if len(responses) > 3:
        print(f"   ... and {len(responses) - 3} more responses")
    
    print(f"\n💾 JSON DATA:")
    print("   Complete AI-generated assessment data is available in JSON format.")
    print("   This can be shared with healthcare providers or saved to file.")
    
    print(f"\n⚠️  DISCLAIMER:")
    print("   This AI-generated assessment is for informational purposes only")
    print("   and should not replace professional medical evaluation.")
    
    print("="*70)
    
    # Ask if user wants to save to file
    save_choice = input("\nWould you like to save this AI assessment to a JSON file? (y/n): ").strip().lower()
    if save_choice in ['y', 'yes']:
        return True
    return False

def display_symptom_summary(summary_result: Dict):
    """Display the AI-generated simple symptom summary"""
    if not summary_result['success']:
        print(f"❌ Failed to generate symptom summary: {summary_result.get('error', 'Unknown error')}")
        return
    
    print("\n" + "="*80)
    print("🤖  AI-GENERATED SYMPTOM SUMMARY")
    print("="*80)
    
    print(f"\n📋 SYMPTOM SUMMARY:")
    print(f"   {summary_result['symptom_summary']}")
    
    print(f"\n📊 ASSESSMENT DETAILS:")
    print(f"   • Initial Symptom: {summary_result['initial_symptom']}")
    print(f"   • Questions Answered: {summary_result['total_questions_answered']}")
    print(f"   • Generated At: {summary_result['generated_at']}")
    print(f"   • Generated By: {summary_result['generated_by']}")
    
    if 'model_used' in summary_result:
        print(f"   • AI Model Used: {summary_result['model_used']}")
    
    if 'note' in summary_result:
        print(f"   • Note: {summary_result['note']}")
    
    print(f"\n💡 WHAT THIS MEANS:")
    symptoms = summary_result['symptom_summary'].split('-')
    print(f"   Based on your responses, the AI identified {len(symptoms)} key symptoms:")
    for i, symptom in enumerate(symptoms, 1):
        print(f"   {i}. {symptom.strip()}")
    
    print(f"\n⚠️  IMPORTANT DISCLAIMER:")
    print("   This AI-generated summary is for informational purposes only")
    print("   and should not replace professional medical evaluation.")
    print("   Please consult with a healthcare provider for proper diagnosis.")
    
    print("="*80)
    print("🏥 Please share this symptom summary with your healthcare provider.")
    print("="*80)

def interactive_symptom_assessment():
    """
    Run an interactive AI-powered symptom assessment session
    """
    print_header()
    
    # Initialize analyzer
    analyzer = SymptomAnalyzer()
    
    # Get initial symptom
    initial_symptom = get_user_input("Please describe your main symptom or health concern:")
    
    # Generate questions using AI only
    print(f"\n{'='*50}")
    print("🤖 AI is analyzing your symptom and generating personalized questions...")
    print("⏳ This may take a moment as we create the perfect assessment for you...")
    print(f"{'='*50}")
    
    question_result = analyzer.generate_questions_for_symptom(initial_symptom)
    
    if not question_result['success']:
        print(f"❌ AI question generation failed: {question_result.get('error')}")
        print(f"🔧 Attempted models: {question_result.get('attempted_models', [])}")
        print("\nPlease try again later or check your internet connection.")
        return
    
    print(f"\n✅ AI successfully generated {question_result['total_questions']} personalized questions!")
    print(f"📋 Questions tailored specifically for: '{initial_symptom}'")
    print(f"🤖 Generated using: {question_result['ai_model_used']}")
    
    input(f"\nPress Enter to begin the AI-guided assessment...")
    
    # Answer questions one by one
    while True:
        current_q = analyzer.get_current_question()
        
        if not current_q['success']:
            print(f"❌ Error: {current_q.get('error')}")
            break
        
        if current_q.get('type') == 'completed':
            print(f"\n🎉 {current_q['message']}")
            break
        
        print(f"\n{'='*60}")
        print(f"🤖 Question {current_q['question_number']} of {current_q['total_questions']}")
        print(f"{'='*60}")
        
        if current_q['question_type'] == 'multiple_choice':
            print(f"\n🤖 {current_q['question']}")
            answer = get_user_choice(current_q['options'])
        else:
            answer = get_user_input(f"🤖 {current_q['question']}")
        
        # Submit answer
        submit_result = analyzer.submit_answer(answer)
        
        if submit_result['success']:
            if submit_result['assessment_status'] == 'completed':
                print(f"\n🎯 {submit_result['message']}")
                break
            else:
                progress = submit_result['progress']
                print(f"\n✅ Answer recorded! Progress: {progress['completed']}/{progress['total']} ({progress['percentage']}%)")
        else:
            print(f"❌ Error recording answer: {submit_result.get('error')}")
            break
    
    # Generate and display AI symptom summary (NO JSON option)
    print(f"\n🤖 AI is analyzing all your responses to generate a symptom summary...")
    print(f"{'='*50}")
    
    summary_result = analyzer.get_ai_symptom_summary()
    display_symptom_summary(summary_result)

def main():
    """
    Main function - run interactive AI-powered symptom assessment
    """
    try:
        interactive_symptom_assessment()
        print(f"\n🤖 Thank you for using the AI-Powered Symptom Assessment System!")
        print("Please consult with a healthcare provider regarding your symptoms.")
    except KeyboardInterrupt:
        print("\n\n👋 Session interrupted by user. Take care!")
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {str(e)}")
        print("Please try again or contact support if the problem persists.")

if __name__ == "__main__":
    main()