class DocumentProcessor {
    constructor() {
        this.supportedTypes = ['application/pdf', 'image/jpeg', 'image/jpg', 'image/png'];
        this.maxFileSize = 10 * 1024 * 1024; // 10MB
    }

    // Validate file
    validateFile(file) {
        if (!this.supportedTypes.includes(file.type)) {
            throw new Error(`Unsupported file type: ${file.type}`);
        }
        
        if (file.size > this.maxFileSize) {
            throw new Error(`File size too large: ${(file.size / 1024 / 1024).toFixed(2)}MB (max 10MB)`);
        }
        
        return true;
    }

    // Extract text from PDF
    async extractTextFromPDF(file) {
        return new Promise((resolve, reject) => {
            const fileReader = new FileReader();
            
            fileReader.onload = async function() {
                try {
                    const typedarray = new Uint8Array(this.result);
                    const pdf = await pdfjsLib.getDocument(typedarray).promise;
                    let fullText = '';
                    
                    for (let i = 1; i <= pdf.numPages; i++) {
                        const page = await pdf.getPage(i);
                        const textContent = await page.getTextContent();
                        const pageText = textContent.items.map(item => item.str).join(' ');
                        fullText += pageText + '\n';
                    }
                    
                    resolve(fullText.trim());
                } catch (error) {
                    reject(error);
                }
            };
            
            fileReader.onerror = () => reject(new Error('Failed to read PDF file'));
            fileReader.readAsArrayBuffer(file);
        });
    }

    // Extract text from image using OCR
    async extractTextFromImage(file) {
        try {
            const result = await Tesseract.recognize(file, 'eng', {
                logger: m => console.log('OCR Progress:', m)
            });
            return result.data.text.trim();
        } catch (error) {
            console.error('OCR Error:', error);
            throw new Error('Failed to extract text from image');
        }
    }

    // Process single file
    async processFile(file, progressCallback = null) {
        try {
            this.validateFile(file);
            
            if (progressCallback) progressCallback(10, 'Starting text extraction...');
            
            let extractedText = '';
            
            if (file.type === 'application/pdf') {
                if (progressCallback) progressCallback(30, 'Extracting text from PDF...');
                extractedText = await this.extractTextFromPDF(file);
            } else if (file.type.startsWith('image/')) {
                if (progressCallback) progressCallback(30, 'Running OCR on image...');
                extractedText = await this.extractTextFromImage(file);
            }
            
            if (progressCallback) progressCallback(80, 'Generating analysis...');
            
            // Generate mock medical analysis
            const analysis = this.generateMockAnalysis(extractedText, file.name);
            
            if (progressCallback) progressCallback(100, 'Processing complete!');
            
            return {
                fileName: file.name,
                fileType: file.type,
                fileSize: file.size,
                extractedText,
                analysis
            };
            
        } catch (error) {
            throw error;
        }
    }

    // Process multiple files
    async processFiles(files, progressCallback = null) {
        const results = [];
        const totalFiles = files.length;
        
        for (let i = 0; i < totalFiles; i++) {
            const file = files[i];
            const fileProgress = (i / totalFiles) * 100;
            
            if (progressCallback) {
                progressCallback(fileProgress, `Processing file ${i + 1} of ${totalFiles}: ${file.name}`);
            }
            
            try {
                const result = await this.processFile(file, (progress, message) => {
                    const overallProgress = fileProgress + (progress / totalFiles);
                    if (progressCallback) progressCallback(overallProgress, message);
                });
                
                results.push(result);
            } catch (error) {
                console.error(`Error processing ${file.name}:`, error);
                results.push({
                    fileName: file.name,
                    error: error.message
                });
            }
        }
        
        return results;
    }

    // Generate mock medical analysis
    generateMockAnalysis(extractedText, fileName) {
        // This is a mock analysis - in real implementation, this would call an AI service
        const mockAnalyses = [
            {
                summary: "Blood work shows normal glucose levels and kidney function. Cholesterol levels are slightly elevated.",
                findings: ["Normal glucose: 95 mg/dL", "Elevated LDL cholesterol: 145 mg/dL", "Normal kidney function"],
                recommendations: ["Consider dietary changes to reduce cholesterol", "Follow up in 3 months", "Increase physical activity"]
            },
            {
                summary: "Chest X-ray reveals clear lungs with no signs of infection or abnormality.",
                findings: ["Clear lung fields", "Normal heart size", "No pleural effusion"],
                recommendations: ["Continue current treatment", "No immediate follow-up required", "Maintain healthy lifestyle"]
            },
            {
                summary: "MRI scan shows mild degenerative changes consistent with normal aging process.",
                findings: ["Mild disc space narrowing", "No herniation detected", "Stable findings compared to previous scan"],
                recommendations: ["Physical therapy recommended", "Continue current pain management", "Follow up in 6 months"]
            }
        ];

        // Select a random mock analysis or generate based on content
        const randomAnalysis = mockAnalyses[Math.floor(Math.random() * mockAnalyses.length)];
        
        return {
            ...randomAnalysis,
            documentType: this.detectDocumentType(extractedText, fileName),
            analysisDate: new Date().toISOString(),
            confidence: Math.random() * 0.3 + 0.7 // Random confidence between 0.7-1.0
        };
    }

    // Detect document type based on content and filename
    detectDocumentType(text, fileName) {
        const lowerText = text.toLowerCase();
        const lowerFileName = fileName.toLowerCase();
        
        if (lowerText.includes('blood') || lowerText.includes('glucose') || lowerFileName.includes('blood')) {
            return 'Blood Test Report';
        } else if (lowerText.includes('x-ray') || lowerText.includes('chest') || lowerFileName.includes('xray')) {
            return 'X-Ray Report';
        } else if (lowerText.includes('mri') || lowerText.includes('magnetic') || lowerFileName.includes('mri')) {
            return 'MRI Report';
        } else if (lowerText.includes('prescription') || lowerFileName.includes('prescription')) {
            return 'Prescription';
        } else if (lowerText.includes('discharge') || lowerFileName.includes('discharge')) {
            return 'Discharge Summary';
        } else {
            return 'Medical Document';
        }
    }

    // Format file size for display
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
}

// Export for use in other files
window.DocumentProcessor = DocumentProcessor;