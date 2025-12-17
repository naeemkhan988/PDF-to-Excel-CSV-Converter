// PDF Converter - Main JavaScript
class PDFConverter {
    constructor() {
        this.currentTaskId = null;
        this.progressInterval = null;
        this.pollingInterval = null;
        this.isProcessing = false;
        this.currentFile = null;
        
        this.init();
    }

    init() {
        this.bindEvents();
        this.initFileDrop();
        this.initTheme();
        this.initAnimations();
        this.checkForExistingTask();
        this.updateStats();
        this.loadHistory();
    }

    bindEvents() {
        // File upload
        const fileInput = document.getElementById('fileInput');
        const uploadArea = document.querySelector('.upload-area');
        const convertBtn = document.getElementById('convertBtn');
        
        if (fileInput) {
            fileInput.addEventListener('change', (e) => this.handleFileSelect(e));
        }
        
        if (uploadArea) {
            uploadArea.addEventListener('click', () => fileInput.click());
        }
        
        if (convertBtn) {
            convertBtn.addEventListener('click', () => this.startConversion());
        }
        
        // Batch upload
        const batchInput = document.getElementById('batchInput');
        if (batchInput) {
            batchInput.addEventListener('change', (e) => this.handleBatchUpload(e));
        }
        
        // Modal close buttons
        document.querySelectorAll('.close-modal').forEach(btn => {
            btn.addEventListener('click', () => this.hideModal());
        });
        
        // Escape key to close modals
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.hideModal();
            }
        });
        
        // Theme toggle
        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            themeToggle.addEventListener('click', () => this.toggleTheme());
        }
        
        // History refresh
        const refreshHistoryBtn = document.getElementById('refreshHistory');
        if (refreshHistoryBtn) {
            refreshHistoryBtn.addEventListener('click', () => this.loadHistory());
        }
        
        // Cleanup button
        const cleanupBtn = document.getElementById('cleanupBtn');
        if (cleanupBtn) {
            cleanupBtn.addEventListener('click', () => this.cleanupFiles());
        }
        
        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + O to open file dialog
            if ((e.ctrlKey || e.metaKey) && e.key === 'o') {
                e.preventDefault();
                if (fileInput) fileInput.click();
            }
        });
    }

    initFileDrop() {
        const uploadArea = document.querySelector('.upload-area');
        if (!uploadArea) return;
        
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('dragover');
        });
        
        uploadArea.addEventListener('dragleave', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
        });
        
        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                if (files.length === 1) {
                    this.handleFileUpload(files[0]);
                } else {
                    this.handleBatchUpload({ target: { files } });
                }
            }
        });
    }

    initTheme() {
        // Check for saved theme or system preference
        const savedTheme = localStorage.getItem('theme');
        const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        const theme = savedTheme || (systemPrefersDark ? 'dark' : 'light');
        
        this.setTheme(theme);
        
        // Update the theme toggle icon
        this.updateThemeIcon(theme);
    }

    initAnimations() {
        // Initialize scroll animations
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('visible');
                }
            });
        }, { threshold: 0.1 });
        
        // Observe all elements with animate-on-scroll class
        document.querySelectorAll('.animate-on-scroll').forEach(el => observer.observe(el));
    }

    setTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('theme', theme);
        this.updateThemeIcon(theme);
    }

    updateThemeIcon(theme) {
        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            const icon = themeToggle.querySelector('i');
            if (icon) {
                icon.className = theme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
            }
        }
    }

    async toggleTheme() {
        try {
            const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
            const newTheme = currentTheme === 'light' ? 'dark' : 'light';
            
            // Try to save to server
            const response = await fetch('/toggle-theme', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
            });
            
            if (response.ok) {
                const data = await response.json();
                this.setTheme(data.theme);
            } else {
                // Fallback to local storage only
                this.setTheme(newTheme);
            }
        } catch (error) {
            // Fallback to local storage only
            const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
            const newTheme = currentTheme === 'light' ? 'dark' : 'light';
            this.setTheme(newTheme);
        }
    }

    handleFileSelect(event) {
        const file = event.target.files[0];
        if (file) {
            this.handleFileUpload(file);
        }
    }

    async handleFileUpload(file) {
        try {
            this.validateFile(file);
            
            // Show file info
            this.showFileInfo(file);
            
            // Update button state
            this.updateConvertButton(true);
            
            // Store file reference
            this.currentFile = file;
            
            // Show success message
            this.showMessage('File ready for conversion!', 'success');
            
        } catch (error) {
            this.showMessage(error.message, 'error');
            this.resetFileInput();
        }
    }

    async handleBatchUpload(event) {
        const files = event.target.files;
        if (!files || files.length === 0) return;
        
        if (files.length > 10) {
            this.showMessage('Maximum 10 files allowed for batch processing', 'warning');
            return;
        }
        
        // Create batch UI
        this.createBatchUI(files);
        
        // Update button
        this.updateConvertButton(true);
    }

    validateFile(file) {
        // Check file type
        if (!file.name.toLowerCase().endsWith('.pdf')) {
            throw new Error('Only PDF files are allowed');
        }
        
        // Check file size (100MB max)
        if (file.size > 100 * 1024 * 1024) {
            throw new Error('File size must be less than 100MB');
        }
        
        // Check if file is empty
        if (file.size === 0) {
            throw new Error('File is empty');
        }
    }

    showFileInfo(file) {
        const fileInfo = document.getElementById('fileInfo');
        if (fileInfo) {
            fileInfo.innerHTML = `
                <div class="file-info-card slide-in-up">
                    <div class="file-header">
                        <div class="file-icon">
                            <i class="fas fa-file-pdf"></i>
                        </div>
                        <div class="file-details">
                            <h4>Ready for Conversion</h4>
                            <p class="text-sm text-gray-500">${new Date().toLocaleTimeString()}</p>
                        </div>
                        <button class="file-remove" onclick="window.pdfConverter.resetFileInput()">
                            <i class="fas fa-times"></i>
                        </button>
                    </div>
                    <div class="file-content">
                        <div class="file-name">
                            <i class="fas fa-file-alt"></i>
                            <span>${this.truncateFilename(file.name)}</span>
                        </div>
                        <div class="file-size">
                            <i class="fas fa-weight"></i>
                            <span>${this.formatFileSize(file.size)}</span>
                        </div>
                        <div class="file-status">
                            <div class="status-indicator"></div>
                            <span>Ready to convert</span>
                        </div>
                    </div>
                </div>
            `;
            fileInfo.classList.remove('hidden');
        }
    }

    truncateFilename(filename) {
        if (filename.length > 30) {
            return filename.substring(0, 15) + '...' + filename.substring(filename.length - 10);
        }
        return filename;
    }

    createBatchUI(files) {
        const batchContainer = document.getElementById('batchContainer');
        if (!batchContainer) return;
        
        let html = `
            <div class="file-info-card">
                <div class="file-header">
                    <div class="file-icon">
                        <i class="fas fa-layer-group"></i>
                    </div>
                    <div class="file-details">
                        <h4>Batch Upload</h4>
                        <p class="text-sm text-gray-500">${files.length} files selected</p>
                    </div>
                    <button class="file-remove" onclick="window.pdfConverter.resetFileInput()">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="space-y-2 max-h-60 overflow-y-auto">
        `;
        
        Array.from(files).forEach((file, index) => {
            html += `
                <div class="flex justify-between items-center py-2 px-3 bg-gray-100 dark:bg-gray-800 rounded-lg">
                    <div class="flex items-center gap-3">
                        <span class="w-6 h-6 rounded-full bg-gradient-to-br from-primary to-accent text-white text-xs flex items-center justify-center font-semibold">
                            ${index + 1}
                        </span>
                        <span class="font-medium">${this.truncateFilename(file.name)}</span>
                    </div>
                    <span class="text-gray-500 text-sm">${this.formatFileSize(file.size)}</span>
                </div>
            `;
        });
        
        html += `</div></div>`;
        batchContainer.innerHTML = html;
        batchContainer.classList.remove('hidden');
    }

    async startConversion() {
        try {
            // Get processing options
            const options = this.getProcessingOptions();
            
            // Validate
            if (!this.currentFile) {
                this.showMessage('Please select a PDF file first', 'error');
                return;
            }
            
            // Create FormData
            const formData = new FormData();
            formData.append('file', this.currentFile);
            
            // Add options to form data
            Object.keys(options).forEach(key => {
                formData.append(key, options[key]);
            });
            
            // Show processing modal
            this.showProcessingModal();
            
            // Send upload request
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            
            if (data.success && data.task_id) {
                this.currentTaskId = data.task_id;
                this.startProgressPolling();
            } else {
                throw new Error(data.error || 'Upload failed');
            }
            
        } catch (error) {
            this.showMessage(`Conversion error: ${error.message}`, 'error');
            this.hideModal();
        }
    }

    getProcessingOptions() {
        return {
            output_format: document.querySelector('select[name="output_format"]').value,
            extract_mode: document.querySelector('select[name="extract_mode"]').value,
            clean_data: document.querySelector('input[name="clean_data"]').checked,
            split_by_page: document.querySelector('input[name="split_by_page"]').checked,
            preserve_formatting: document.querySelector('input[name="preserve_formatting"]')?.checked || false
        };
    }

    startProgressPolling() {
        if (this.pollingInterval) {
            clearInterval(this.pollingInterval);
        }
        
        this.pollingInterval = setInterval(() => {
            this.checkProgress();
        }, 1000);
    }

    async checkProgress() {
        if (!this.currentTaskId) return;
        
        try {
            const response = await fetch(`/status/${this.currentTaskId}`);
            const data = await response.json();
            
            if (data.status === 'completed') {
                clearInterval(this.pollingInterval);
                this.showResultModal(data);
            } else if (data.status === 'error') {
                clearInterval(this.pollingInterval);
                this.showError(data.message);
                this.hideModal();
            } else {
                this.updateProgress(data);
            }
            
        } catch (error) {
            console.error('Progress check error:', error);
        }
    }

    updateProgress(data) {
        const progressBar = document.getElementById('progressBar');
        const progressText = document.getElementById('progressText');
        const progressMessage = document.getElementById('progressMessage');
        
        if (progressBar) {
            progressBar.style.width = `${data.progress || 0}%`;
        }
        
        if (progressText) {
            progressText.textContent = `${data.progress || 0}%`;
        }
        
        if (progressMessage) {
            progressMessage.textContent = data.message || 'Processing...';
        }
        
        // Update metadata if available
        if (data.metadata) {
            const metadataDiv = document.getElementById('metadataInfo');
            if (metadataDiv) {
                metadataDiv.innerHTML = `
                    <div class="flex justify-between items-center py-2">
                        <span class="font-medium">Pages:</span>
                        <span class="font-semibold">${data.metadata.page_count || 'N/A'}</span>
                    </div>
                    <div class="flex justify-between items-center py-2">
                        <span class="font-medium">File Size:</span>
                        <span class="font-semibold">${data.metadata.size_mb || 'N/A'} MB</span>
                    </div>
                `;
            }
        }
    }

    showProcessingModal() {
        const modal = document.getElementById('processingModal');
        if (modal) {
            modal.classList.add('active');
            document.body.style.overflow = 'hidden';
        }
    }

    hideModal() {
        const modals = document.querySelectorAll('.modal-overlay');
        modals.forEach(modal => {
            modal.classList.remove('active');
        });
        document.body.style.overflow = '';
    }

    showResultModal(data) {
        this.hideModal();
        
        const modal = document.getElementById('resultModal');
        if (!modal) return;
        
        // Update modal content
        const resultContent = modal.querySelector('.result-content');
        if (resultContent) {
            resultContent.innerHTML = this.generateResultHTML(data);
        }
        
        // Show modal
        modal.classList.add('active');
        document.body.style.overflow = 'hidden';
        
        // Load preview
        this.loadPreview();
        
        // Bind download button after DOM is updated
        setTimeout(() => {
            const downloadBtn = modal.querySelector('.download-btn');
            if (downloadBtn) {
                downloadBtn.addEventListener('click', (e) => this.handleDownload(e));
            }
        }, 100);
    }

    generateResultHTML(data) {
        return `
            <div class="text-center">
                <div class="w-20 h-20 rounded-full bg-gradient-to-br from-green-400 to-green-600 flex items-center justify-center mx-auto mb-6 shadow-lg">
                    <i class="fas fa-check text-white text-3xl"></i>
                </div>
                <h2 class="text-3xl font-bold mb-2">Conversion Successful!</h2>
                <p class="text-gray-600 mb-8">Your PDF has been converted to ${data.output_file.endsWith('.xlsx') ? 'Excel' : 'CSV'} format</p>
                
                <div class="result-stats">
                    <div class="stat-item">
                        <div class="stat-value">${data.row_count || 0}</div>
                        <div class="stat-label">Total Rows</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value">${data.col_count || 0}</div>
                        <div class="stat-label">Total Columns</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value">${data.file_size ? data.file_size.toFixed(1) : '0'}</div>
                        <div class="stat-label">File Size (MB)</div>
                    </div>
                </div>
                
                <div class="preview-section mt-8" id="previewSection">
                    <div class="spinner mx-auto"></div>
                    <p class="text-sm text-gray-500 mt-2">Loading preview...</p>
                </div>
                
                <div class="flex gap-4 justify-center mt-8">
                    <button class="btn btn-primary download-btn px-8" data-filename="${data.output_file}">
                        <i class="fas fa-download mr-2"></i> Download ${data.output_file.endsWith('.xlsx') ? 'Excel' : 'CSV'}
                    </button>
                    <button class="btn btn-outline close-modal px-8">
                        <i class="fas fa-times mr-2"></i> Close
                    </button>
                </div>
            </div>
        `;
    }

    async loadPreview() {
        const previewSection = document.getElementById('previewSection');
        if (!previewSection) return;
        
        try {
            const response = await fetch(`/preview/${this.currentTaskId}`);
            const data = await response.json();
            
            if (data.success) {
                let tableHTML = `
                    <div class="bg-white dark:bg-gray-800 rounded-xl shadow-lg overflow-hidden">
                        <div class="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
                            <h3 class="font-semibold text-lg">Data Preview (First 5 rows)</h3>
                        </div>
                        <div class="overflow-x-auto">
                            <table class="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                                <thead class="bg-gray-50 dark:bg-gray-700">
                                    <tr>
                                        ${data.columns.map(col => `<th class="px-6 py-3 text-left text-xs font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider">${this.escapeHtml(col)}</th>`).join('')}
                                    </tr>
                                </thead>
                                <tbody class="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
                `;
                
                data.preview.forEach(row => {
                    tableHTML += '<tr>';
                    data.columns.forEach(col => {
                        tableHTML += `<td class="px-6 py-4 whitespace-nowrap text-sm text-gray-700 dark:text-gray-300">${this.escapeHtml(row[col] || '')}</td>`;
                    });
                    tableHTML += '</tr>';
                });
                
                tableHTML += `
                                </tbody>
                            </table>
                        </div>
                        <div class="px-6 py-4 border-t border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700">
                            <p class="text-sm text-gray-600 dark:text-gray-400">
                                Showing ${data.preview.length} of ${data.shape[0]} rows, ${data.shape[1]} columns
                            </p>
                        </div>
                    </div>
                `;
                
                previewSection.innerHTML = tableHTML;
            } else {
                previewSection.innerHTML = `
                    <div class="message message-info">
                        <i class="fas fa-info-circle"></i>
                        <span>Preview not available</span>
                    </div>
                `;
            }
        } catch (error) {
            previewSection.innerHTML = `
                <div class="message message-warning">
                    <i class="fas fa-exclamation-triangle"></i>
                    <span>Could not load preview</span>
                </div>
            `;
        }
    }

    async handleDownload(event) {
        const filename = event.target.dataset.filename;
        if (!filename) return;
        
        try {
            // Show downloading message
            this.showMessage('Starting download...', 'info');
            
            // Create download link
            const link = document.createElement('a');
            link.href = `/download/${filename}`;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            
            // Show success message
            setTimeout(() => {
                this.showMessage('Download started successfully!', 'success');
            }, 500);
            
        } catch (error) {
            this.showMessage(`Download error: ${error.message}`, 'error');
        }
    }

    showMessage(message, type = 'info') {
        // Remove existing messages
        const existing = document.querySelectorAll('.message');
        existing.forEach(msg => {
            if (msg.parentNode) {
                msg.classList.add('fade-out');
                setTimeout(() => msg.remove(), 300);
            }
        });
        
        // Create message element
        const messageDiv = document.createElement('div');
        messageDiv.className = `message message-${type} slide-in-up`;
        messageDiv.innerHTML = `
            <div class="flex items-start gap-3">
                <div class="flex-shrink-0">
                    <i class="fas fa-${type === 'error' ? 'exclamation-circle' : 
                                      type === 'success' ? 'check-circle' : 
                                      type === 'warning' ? 'exclamation-triangle' : 'info-circle'}"></i>
                </div>
                <div class="flex-1">
                    <p class="text-sm font-medium">${message}</p>
                </div>
                <button class="close-message text-gray-400 hover:text-gray-600">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;
        
        // Add to page
        const container = document.querySelector('.container') || document.body;
        container.insertBefore(messageDiv, container.firstChild);
        
        // Auto remove after 5 seconds
        setTimeout(() => {
            if (messageDiv.parentNode) {
                messageDiv.classList.add('fade-out');
                setTimeout(() => messageDiv.remove(), 300);
            }
        }, 5000);
        
        // Close button
        messageDiv.querySelector('.close-message').addEventListener('click', () => {
            messageDiv.classList.add('fade-out');
            setTimeout(() => messageDiv.remove(), 300);
        });
    }

    showError(message) {
        this.showMessage(message, 'error');
    }

    updateConvertButton(enabled) {
        const convertBtn = document.getElementById('convertBtn');
        if (convertBtn) {
            convertBtn.disabled = !enabled;
            if (enabled) {
                convertBtn.classList.remove('opacity-50', 'cursor-not-allowed');
            } else {
                convertBtn.classList.add('opacity-50', 'cursor-not-allowed');
            }
        }
    }

    resetFileInput() {
        const fileInput = document.getElementById('fileInput');
        if (fileInput) {
            fileInput.value = '';
        }
        
        const batchInput = document.getElementById('batchInput');
        if (batchInput) {
            batchInput.value = '';
        }
        
        this.currentFile = null;
        this.updateConvertButton(false);
        
        const fileInfo = document.getElementById('fileInfo');
        if (fileInfo) {
            fileInfo.classList.add('hidden');
        }
        
        const batchContainer = document.getElementById('batchContainer');
        if (batchContainer) {
            batchContainer.classList.add('hidden');
        }
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    checkForExistingTask() {
        const urlParams = new URLSearchParams(window.location.search);
        const taskId = urlParams.get('task_id');
        
        if (taskId) {
            this.currentTaskId = taskId;
            this.showProcessingModal();
            this.startProgressPolling();
        }
    }

    async updateStats() {
        try {
            const response = await fetch('/stats');
            const data = await response.json();
            
            if (data.success) {
                const totalConversions = document.getElementById('totalConversions');
                const totalRows = document.getElementById('totalRows');
                
                if (totalConversions) {
                    totalConversions.textContent = data.stats.total_conversions;
                }
                
                if (totalRows) {
                    totalRows.textContent = data.stats.total_rows.toLocaleString();
                }
            }
        } catch (error) {
            // Silent fail for stats
        }
    }

    async loadHistory() {
        try {
            const response = await fetch('/history');
            const data = await response.json();
            
            const historyList = document.getElementById('historyList');
            if (historyList && data.history) {
                let html = '';
                
                data.history.slice(0, 10).forEach(item => {
                    const date = new Date(item.timestamp).toLocaleString();
                    html += `
                        <div class="flex items-center justify-between p-4 hover:bg-gray-50 dark:hover:bg-gray-800 rounded-lg transition-colors animate-on-scroll">
                            <div class="flex-1 min-w-0">
                                <div class="flex items-center gap-3">
                                    <div class="w-10 h-10 rounded-lg bg-gradient-to-br from-primary to-accent flex items-center justify-center">
                                        <i class="fas fa-file-pdf text-white"></i>
                                    </div>
                                    <div>
                                        <div class="font-medium text-gray-900 dark:text-gray-100 truncate">${item.filename}</div>
                                        <div class="text-sm text-gray-500 dark:text-gray-400">${date}</div>
                                    </div>
                                </div>
                            </div>
                            <div class="flex items-center gap-4">
                                <div class="text-right">
                                    <div class="font-semibold text-primary">${item.rows} rows</div>
                                    <div class="text-sm text-gray-500 dark:text-gray-400">${item.columns} cols</div>
                                </div>
                                <i class="fas fa-chevron-right text-gray-400"></i>
                            </div>
                        </div>
                    `;
                });
                
                if (html === '') {
                    html = `
                        <div class="text-center py-12">
                            <i class="fas fa-history text-4xl text-gray-400 mb-4"></i>
                            <p class="text-gray-500">No conversion history yet</p>
                            <p class="text-sm text-gray-400 mt-2">Convert your first PDF to see it here</p>
                        </div>
                    `;
                }
                
                historyList.innerHTML = html;
            }
        } catch (error) {
            console.error('Error loading history:', error);
        }
    }

    async cleanupFiles() {
        if (!confirm('Are you sure you want to delete all uploaded and converted files? This action cannot be undone.')) {
            return;
        }
        
        try {
            const response = await fetch('/cleanup', { method: 'POST' });
            const data = await response.json();
            
            if (data.success) {
                this.showMessage(`Cleaned up ${data.deleted_count} files`, 'success');
                this.loadHistory();
                this.updateStats();
            } else {
                throw new Error(data.error);
            }
        } catch (error) {
            this.showMessage(`Cleanup failed: ${error.message}`, 'error');
        }
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.pdfConverter = new PDFConverter();
    
    // Initialize tooltips and other UI enhancements
    setTimeout(() => {
        // Make all elements with tooltip attribute show tooltip on hover
        document.querySelectorAll('[data-tooltip]').forEach(element => {
            element.addEventListener('mouseenter', (e) => {
                const tooltip = e.target.getAttribute('data-tooltip');
                if (tooltip) {
                    const tooltipEl = document.createElement('div');
                    tooltipEl.className = 'absolute z-50 px-3 py-2 text-sm font-medium text-white bg-gray-900 rounded-lg shadow-sm tooltip';
                    tooltipEl.textContent = tooltip;
                    tooltipEl.style.top = `${e.target.offsetTop - 35}px`;
                    tooltipEl.style.left = `${e.target.offsetLeft + e.target.offsetWidth/2 - tooltipEl.offsetWidth/2}px`;
                    document.body.appendChild(tooltipEl);
                    
                    e.target._tooltip = tooltipEl;
                }
            });
            
            element.addEventListener('mouseleave', (e) => {
                if (e.target._tooltip) {
                    e.target._tooltip.remove();
                    delete e.target._tooltip;
                }
            });
        });
    }, 1000);
});