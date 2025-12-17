from flask import Flask, render_template, request, jsonify, send_file, g, session
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge
import os
import uuid
import logging
import threading
import time
from datetime import datetime, timedelta
import pandas as pd
import json
import shutil

from utils.pdf_processor import PDFProcessor
from utils.data_cleaner import DataCleaner
from config import Config

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(app.config['LOG_DIR'], 'app.log')),
        logging.FileHandler(os.path.join(app.config['LOG_DIR'], 'pdf_converter.log')),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# In-memory storage for processing status
processing_status = {}
completed_files = {}
file_lock = threading.Lock()

def allowed_file(filename):
    """Check if file has allowed extension"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def background_processing(task_id, filepath, options):
    """Background thread for PDF processing"""
    try:
        with file_lock:
            processing_status[task_id] = {
                'status': 'processing',
                'progress': 10,
                'message': 'Initializing PDF processor...',
                'start_time': datetime.now().isoformat(),
                'filename': os.path.basename(filepath).split('_', 1)[-1]
            }
        
        # Initialize processor
        processor = PDFProcessor(filepath)
        
        # Validate PDF
        processing_status[task_id]['progress'] = 20
        processing_status[task_id]['message'] = 'Validating PDF file...'
        
        is_valid, validation_msg = processor.validate_pdf()
        if not is_valid:
            processing_status[task_id] = {
                'status': 'error',
                'message': f'Invalid PDF: {validation_msg}',
                'error': validation_msg
            }
            return
        
        # Get metadata
        metadata = processor.extract_metadata()
        with file_lock:
            processing_status[task_id]['metadata'] = metadata
            processing_status[task_id]['progress'] = 30
            processing_status[task_id]['message'] = f'Processing {metadata["page_count"]} pages...'
        
        # Process based on mode
        if options.get('extract_mode') == 'tables':
            processing_status[task_id]['message'] = 'Extracting tables...'
            df = processor.extract_tables_chunked()
        elif options.get('extract_mode') == 'text':
            processing_status[task_id]['message'] = 'Extracting text...'
            df = processor.extract_text()
        else:  # all
            processing_status[task_id]['message'] = 'Extracting all data...'
            df = processor.extract_all()
        
        with file_lock:
            processing_status[task_id]['progress'] = 60
        
        # Clean data if requested
        if options.get('clean_data'):
            processing_status[task_id]['message'] = 'Cleaning data...'
            cleaner = DataCleaner()
            df = cleaner.clean_dataframe(df)
            cleaning_report = cleaner.generate_report(df)
            with file_lock:
                processing_status[task_id]['cleaning_report'] = cleaning_report
        
        with file_lock:
            processing_status[task_id]['progress'] = 80
        
        # Save output
        output_format = options.get('output_format', 'excel')
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        original_name = os.path.splitext(os.path.basename(filepath).split('_', 1)[-1])[0]
        output_filename = f"{timestamp}_{original_name}"
        
        if output_format == 'csv':
            output_path = os.path.join(app.config['OUTPUT_FOLDER'], f"{output_filename}.csv")
            df.to_csv(output_path, index=False, encoding='utf-8')
        else:
            output_path = os.path.join(app.config['OUTPUT_FOLDER'], f"{output_filename}.xlsx")
            
            # Handle large datasets by splitting
            if len(df) > 1000000:  # More than 1M rows
                processing_status[task_id]['message'] = 'Splitting large dataset...'
                # Split into multiple sheets
                with pd.ExcelWriter(output_path, engine='xlsxwriter') as writer:
                    chunks = [df[i:i+1000000] for i in range(0, len(df), 1000000)]
                    for i, chunk in enumerate(chunks):
                        sheet_name = f'Data_{i+1}'[:31]
                        chunk.to_excel(writer, sheet_name=sheet_name, index=False)
            else:
                if options.get('split_by_page') and 'page' in df.columns:
                    with pd.ExcelWriter(output_path, engine='xlsxwriter') as writer:
                        for page_num in sorted(df['page'].unique()):
                            page_data = df[df['page'] == page_num]
                            sheet_name = f'Page_{int(page_num)}'[:31]
                            page_data.to_excel(writer, sheet_name=sheet_name, index=False)
                else:
                    df.to_excel(output_path, index=False)
        
        with file_lock:
            processing_status[task_id]['progress'] = 100
            processing_status[task_id]['status'] = 'completed'
            processing_status[task_id]['message'] = 'Processing complete!'
            processing_status[task_id]['output_file'] = os.path.basename(output_path)
            processing_status[task_id]['row_count'] = len(df)
            processing_status[task_id]['col_count'] = len(df.columns)
            processing_status[task_id]['file_size'] = round(os.path.getsize(output_path) / (1024*1024), 2)
            processing_status[task_id]['end_time'] = datetime.now().isoformat()
            
            # Store in completed files
            completed_files[task_id] = processing_status[task_id].copy()
        
        logger.info(f"Processing completed: {task_id}, Rows: {len(df)}")
        
    except Exception as e:
        logger.error(f"Error in background processing {task_id}: {str(e)}", exc_info=True)
        with file_lock:
            processing_status[task_id] = {
                'status': 'error',
                'message': f'Processing error: {str(e)}',
                'error': str(e)
            }

def cleanup_old_files():
    """Clean up old files periodically"""
    while True:
        try:
            cutoff_time = datetime.now() - timedelta(hours=app.config['FILE_RETENTION_HOURS'])
            
            for folder in [app.config['UPLOAD_FOLDER'], app.config['OUTPUT_FOLDER'], app.config['TEMP_FOLDER']]:
                if os.path.exists(folder):
                    for filename in os.listdir(folder):
                        filepath = os.path.join(folder, filename)
                        try:
                            if os.path.isfile(filepath):
                                file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                                if file_time < cutoff_time:
                                    os.remove(filepath)
                                    logger.info(f"Cleaned up old file: {filepath}")
                        except Exception as e:
                            logger.error(f"Error cleaning file {filepath}: {e}")
        except Exception as e:
            logger.error(f"Error in cleanup thread: {e}")
        
        time.sleep(3600)  # Run every hour

# Start cleanup thread
cleanup_thread = threading.Thread(target=cleanup_old_files, daemon=True)
cleanup_thread.start()

@app.before_request
def before_request():
    """Set theme based on cookie or system preference"""
    theme = request.cookies.get('theme', 'light')
    g.theme = theme
    g.is_dark = theme == 'dark'

@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/toggle-theme', methods=['POST'])
def toggle_theme():
    """Toggle between light and dark theme"""
    current_theme = request.cookies.get('theme', 'light')
    new_theme = 'dark' if current_theme == 'light' else 'light'
    
    resp = jsonify({'success': True, 'theme': new_theme})
    resp.set_cookie('theme', new_theme, max_age=30*24*60*60)
    return resp

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file type. Only PDF files are allowed.'}), 400
    
    try:
        # Check file size
        file.seek(0, 2)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > app.config['MAX_CONTENT_LENGTH']:
            return jsonify({
                'success': False,
                'error': f'File too large. Maximum size is {app.config["MAX_CONTENT_LENGTH"]/(1024*1024):.0f}MB'
            }), 400
        
        # Save file
        filename = secure_filename(file.filename)
        task_id = str(uuid.uuid4())
        save_filename = f"{task_id}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], save_filename)
        file.save(filepath)
        
        # Get processing options
        options = {
            'output_format': request.form.get('output_format', 'excel'),
            'extract_mode': request.form.get('extract_mode', 'tables'),
            'clean_data': request.form.get('clean_data') == 'true',
            'split_by_page': request.form.get('split_by_page') == 'true',
            'preserve_formatting': request.form.get('preserve_formatting') == 'true'
        }
        
        # Initialize processing status
        with file_lock:
            processing_status[task_id] = {
                'status': 'queued',
                'progress': 0,
                'message': 'Waiting to start processing...',
                'filename': filename,
                'file_size_mb': round(file_size/(1024*1024), 2),
                'options': options
            }
        
        # Start background processing
        thread = threading.Thread(
            target=background_processing,
            args=(task_id, filepath, options),
            daemon=True
        )
        thread.start()
        
        return jsonify({
            'success': True,
            'task_id': task_id,
            'filename': filename,
            'message': 'File uploaded successfully. Processing started.'
        })
        
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        return jsonify({'success': False, 'error': f'Upload failed: {str(e)}'}), 500

@app.route('/status/<task_id>')
def get_status(task_id):
    """Get processing status"""
    with file_lock:
        if task_id in processing_status:
            return jsonify(processing_status[task_id])
        elif task_id in completed_files:
            return jsonify(completed_files[task_id])
    return jsonify({'status': 'not_found', 'message': 'Task not found'}), 404

@app.route('/download/<filename>')
def download_file(filename):
    """Download converted file"""
    try:
        filepath = os.path.join(app.config['OUTPUT_FOLDER'], filename)
        if os.path.exists(filepath):
            return send_file(
                filepath,
                as_attachment=True,
                download_name=filename,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' 
                if filename.endswith('.xlsx') else 'text/csv'
            )
        return jsonify({'success': False, 'error': 'File not found'}), 404
    except Exception as e:
        logger.error(f"Download error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/preview/<task_id>')
def preview_data(task_id):
    """Preview first few rows of converted data"""
    try:
        with file_lock:
            if task_id in completed_files:
                output_file = completed_files[task_id].get('output_file')
                if output_file:
                    filepath = os.path.join(app.config['OUTPUT_FOLDER'], output_file)
                    
                    if output_file.endswith('.xlsx'):
                        df = pd.read_excel(filepath, nrows=10)
                    else:
                        df = pd.read_csv(filepath, nrows=10)
                    
                    return jsonify({
                        'success': True,
                        'preview': df.head(5).to_dict(orient='records'),
                        'columns': list(df.columns),
                        'shape': df.shape
                    })
        
        return jsonify({'success': False, 'error': 'Preview not available'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/batch', methods=['POST'])
def batch_process():
    """Process multiple PDFs"""
    files = request.files.getlist('files[]')
    if not files or files[0].filename == '':
        return jsonify({'success': False, 'error': 'No files uploaded'}), 400
    
    task_ids = []
    for file in files:
        if allowed_file(file.filename):
            filename = secure_filename(file.filename)
            task_id = str(uuid.uuid4())
            save_filename = f"{task_id}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], save_filename)
            file.save(filepath)
            
            with file_lock:
                processing_status[task_id] = {
                    'status': 'queued',
                    'progress': 0,
                    'message': 'Waiting for batch processing...',
                    'filename': filename,
                    'batch': True
                }
            task_ids.append(task_id)
    
    # Process each file in batch
    options = {
        'output_format': request.form.get('output_format', 'excel'),
        'clean_data': request.form.get('clean_data') == 'true'
    }
    
    for task_id in task_ids:
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            if filename.startswith(task_id):
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                thread = threading.Thread(
                    target=background_processing,
                    args=(task_id, filepath, options),
                    daemon=True
                )
                thread.start()
                break
    
    return jsonify({
        'success': True,
        'task_ids': task_ids,
        'count': len(task_ids),
        'message': f'Batch processing started for {len(task_ids)} files'
    })

@app.route('/history')
def get_history():
    """Get processing history"""
    with file_lock:
        history = []
        for task_id, data in completed_files.items():
            history.append({
                'task_id': task_id,
                'filename': data.get('filename', 'Unknown'),
                'timestamp': data.get('end_time', ''),
                'rows': data.get('row_count', 0),
                'columns': data.get('col_count', 0),
                'file_size_mb': data.get('file_size', 0),
                'status': data.get('status', 'completed')
            })
    
    history.sort(key=lambda x: x['timestamp'], reverse=True)
    
    return jsonify({'success': True, 'history': history[:50]})

@app.route('/stats')
def get_stats():
    """Get application statistics"""
    upload_count = len(os.listdir(app.config['UPLOAD_FOLDER'])) if os.path.exists(app.config['UPLOAD_FOLDER']) else 0
    output_count = len(os.listdir(app.config['OUTPUT_FOLDER'])) if os.path.exists(app.config['OUTPUT_FOLDER']) else 0
    
    # Get recent history stats
    with file_lock:
        total_rows = sum(data.get('row_count', 0) for data in completed_files.values())
        total_columns = sum(data.get('col_count', 0) for data in completed_files.values())
    
    return jsonify({
        'success': True,
        'stats': {
            'uploads': upload_count,
            'outputs': output_count,
            'total_conversions': len(completed_files),
            'total_rows': total_rows,
            'total_columns': total_columns,
            'active_tasks': len([t for t in processing_status.values() if t.get('status') in ['processing', 'queued']])
        }
    })

@app.route('/cleanup', methods=['POST'])
def manual_cleanup():
    """Manual cleanup endpoint"""
    try:
        deleted_count = 0
        for folder in [app.config['UPLOAD_FOLDER'], app.config['OUTPUT_FOLDER'], app.config['TEMP_FOLDER']]:
            if os.path.exists(folder):
                for filename in os.listdir(folder):
                    filepath = os.path.join(folder, filename)
                    if os.path.isfile(filepath):
                        os.remove(filepath)
                        deleted_count += 1
        
        with file_lock:
            processing_status.clear()
            completed_files.clear()
        
        return jsonify({
            'success': True,
            'message': f'Cleaned up {deleted_count} files',
            'deleted_count': deleted_count
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.errorhandler(404)
def not_found(error):
    return render_template('error.html', error="Page not found", error_code=404), 404

@app.errorhandler(500)
def server_error(error):
    return render_template('error.html', error="Internal server error", error_code=500), 500

@app.errorhandler(RequestEntityTooLarge)
def file_too_large(error):
    return jsonify({
        'success': False,
        'error': f'File too large. Maximum size is {app.config["MAX_CONTENT_LENGTH"]/(1024*1024):.0f}MB'
    }), 413

if __name__ == '__main__':
    # Create necessary directories
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)
    os.makedirs(app.config['TEMP_FOLDER'], exist_ok=True)
    os.makedirs(app.config['CACHE_DIR'], exist_ok=True)
    os.makedirs(app.config['LOG_DIR'], exist_ok=True)
    os.makedirs(app.config['OCR_MODELS_DIR'], exist_ok=True)
    
    logger.info("Starting PDF Converter Application...")
    logger.info(f"Upload folder: {app.config['UPLOAD_FOLDER']}")
    logger.info(f"Max file size: {app.config['MAX_CONTENT_LENGTH']/(1024*1024)}MB")
    
    app.run(
        host=app.config.get('HOST', '0.0.0.0'),
        port=app.config.get('PORT', 5000),
        debug=app.config.get('DEBUG', True),
        threaded=True
    )