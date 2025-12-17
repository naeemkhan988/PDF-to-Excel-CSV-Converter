import pdfplumber
import pandas as pd
import numpy as np
import os
import logging
from typing import List, Dict, Any, Optional, Tuple
import warnings
from datetime import datetime
import io
import pikepdf
import tempfile
import hashlib

warnings.filterwarnings('ignore')

logger = logging.getLogger(__name__)

class PDFProcessor:
    """Advanced PDF processor with support for large files and chunked processing"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.pdf_size = os.path.getsize(pdf_path)
        self.metadata = {}
        self.page_count = 0
        self.temp_dir = tempfile.mkdtemp(prefix='pdf_processor_')
        
    def __del__(self):
        """Cleanup temporary files"""
        try:
            if os.path.exists(self.temp_dir):
                import shutil
                shutil.rmtree(self.temp_dir, ignore_errors=True)
        except:
            pass
    
    def extract_metadata(self) -> Dict[str, Any]:
        """Extract PDF metadata"""
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                self.metadata = {
                    'filename': os.path.basename(self.pdf_path),
                    'size_mb': round(self.pdf_size / (1024 * 1024), 2),
                    'page_count': len(pdf.pages),
                    'processing_time': None,
                    'created_at': datetime.now().isoformat()
                }
                self.page_count = len(pdf.pages)
            return self.metadata
        except Exception as e:
            logger.error(f"Error extracting metadata: {str(e)}")
            return {'filename': os.path.basename(self.pdf_path), 'error': str(e)}
    
    def extract_tables_chunked(self, chunk_size: int = 50) -> pd.DataFrame:
        """Extract tables from PDF with chunked processing for large files"""
        all_data = []
        start_time = datetime.now()
        
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                total_pages = len(pdf.pages)
                
                # Process in chunks to manage memory
                for chunk_start in range(0, total_pages, chunk_size):
                    chunk_end = min(chunk_start + chunk_size, total_pages)
                    
                    for page_num in range(chunk_start, chunk_end):
                        try:
                            page = pdf.pages[page_num]
                            tables = page.extract_tables()
                            
                            for table_idx, table in enumerate(tables):
                                if table:
                                    # Clean table data
                                    cleaned_table = self._clean_table(table)
                                    if cleaned_table:
                                        # Create DataFrame for this table
                                        if cleaned_table[0]:  # Check if header exists
                                            df = pd.DataFrame(cleaned_table[1:], columns=cleaned_table[0])
                                        else:
                                            df = pd.DataFrame(cleaned_table)
                                        
                                        df['page'] = page_num + 1
                                        df['table_id'] = table_idx + 1
                                        df['source'] = 'table'
                                        all_data.append(df)
                        except Exception as e:
                            logger.warning(f"Error processing page {page_num + 1}: {str(e)}")
                            continue
            
            if all_data:
                # Combine all tables
                combined_df = pd.concat(all_data, ignore_index=True, sort=False)
            else:
                # Fallback to text extraction
                combined_df = self.extract_text()
            
            processing_time = (datetime.now() - start_time).total_seconds()
            self.metadata['processing_time'] = processing_time
            
            return combined_df
            
        except Exception as e:
            logger.error(f"Error in table extraction: {str(e)}")
            raise
    
    def _clean_table(self, table: List[List]) -> List[List]:
        """Clean and normalize table data"""
        if not table:
            return []
        
        # Remove completely empty rows
        cleaned = []
        for row in table:
            # Check if row has any non-empty cells
            if any(cell is not None and str(cell).strip() for cell in row):
                cleaned_row = []
                for cell in row:
                    if cell is None:
                        cleaned_row.append('')
                    else:
                        # Clean cell content
                        cell_str = str(cell).strip()
                        # Remove extra whitespace
                        cell_str = ' '.join(cell_str.split())
                        cleaned_row.append(cell_str)
                cleaned.append(cleaned_row)
        
        # Handle merged cells by filling forward
        if cleaned:
            # Transpose to work with columns
            transposed = list(map(list, zip(*cleaned)))
            filled = []
            for col in transposed:
                current = ''
                filled_col = []
                for cell in col:
                    if cell and cell.strip():
                        current = cell
                    filled_col.append(current)
                filled.append(filled_col)
            
            # Transpose back
            cleaned = list(map(list, zip(*filled)))
        
        return cleaned
    
    def extract_text(self) -> pd.DataFrame:
        """Extract text from PDF with page information"""
        text_data = []
        
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text()
                    if text:
                        lines = text.split('\n')
                        for line_num, line in enumerate(lines, 1):
                            if line.strip():
                                text_data.append({
                                    'page': page_num,
                                    'line': line_num,
                                    'content': line.strip(),
                                    'source': 'text'
                                })
                    else:
                        # Page with no text
                        text_data.append({
                            'page': page_num,
                            'line': 1,
                            'content': '[No extractable text]',
                            'source': 'text'
                        })
            
            return pd.DataFrame(text_data)
            
        except Exception as e:
            logger.error(f"Error in text extraction: {str(e)}")
            return pd.DataFrame(columns=['page', 'line', 'content', 'source'])
    
    def extract_all(self) -> pd.DataFrame:
        """Extract both tables and text"""
        tables_df = self.extract_tables_chunked()
        text_df = self.extract_text()
        
        # Combine both
        if not tables_df.empty and not text_df.empty:
            combined_df = pd.concat([tables_df, text_df], ignore_index=True)
        elif not tables_df.empty:
            combined_df = tables_df
        else:
            combined_df = text_df
        
        return combined_df
    
    def extract_with_images(self, output_dir: str = None) -> Tuple[pd.DataFrame, List[str]]:
        """Extract both data and images"""
        if output_dir is None:
            output_dir = self.temp_dir
        
        image_paths = []
        
        try:
            # Extract images using pikepdf
            pdf = pikepdf.open(self.pdf_path)
            
            for page_num, page in enumerate(pdf.pages, 1):
                # Extract images from page
                if '/Resources' in page and '/XObject' in page['/Resources']:
                    xobjects = page['/Resources']['/XObject']
                    for obj_name, obj in xobjects.items():
                        if obj['/Subtype'] == '/Image':
                            try:
                                # Save image
                                image_data = obj.read_raw_bytes()
                                image_ext = '.png'  # Default extension
                                if '/Filter' in obj:
                                    if obj['/Filter'] == '/DCTDecode':
                                        image_ext = '.jpg'
                                    elif obj['/Filter'] == '/FlateDecode':
                                        image_ext = '.png'
                                
                                image_filename = f"page_{page_num}_{obj_name.replace('/', '')}{image_ext}"
                                image_path = os.path.join(output_dir, image_filename)
                                
                                with open(image_path, 'wb') as f:
                                    f.write(image_data)
                                
                                image_paths.append(image_path)
                            except Exception as e:
                                logger.warning(f"Failed to extract image: {e}")
                                continue
            
            pdf.close()
            
        except Exception as e:
            logger.error(f"Error extracting images: {str(e)}")
        
        # Extract data
        data_df = self.extract_all()
        
        return data_df, image_paths
    
    def validate_pdf(self) -> Tuple[bool, str]:
        """Validate PDF file"""
        try:
            # Check file exists
            if not os.path.exists(self.pdf_path):
                return False, "File does not exist"
            
            # Check file size
            if self.pdf_size == 0:
                return False, "File is empty"
            
            if self.pdf_size > 500 * 1024 * 1024:  # 500MB
                return False, "File too large (max 500MB)"
            
            # Try to open with pdfplumber
            with pdfplumber.open(self.pdf_path) as pdf:
                page_count = len(pdf.pages)
                if page_count == 0:
                    return False, "PDF has no pages"
                
                if page_count > 10000:
                    return False, "Too many pages (max 10,000)"
                
                # Check if encrypted
                try:
                    # Try to extract text from first page
                    first_page = pdf.pages[0]
                    _ = first_page.extract_text()
                except Exception as e:
                    if 'encrypted' in str(e).lower():
                        return False, "PDF is encrypted/password protected"
            
            return True, "PDF is valid"
            
        except Exception as e:
            return False, f"Invalid PDF: {str(e)}"
    
    def optimize_for_large_pdf(self) -> str:
        """Optimize PDF for processing (reduce size, remove images)"""
        try:
            optimized_path = os.path.join(self.temp_dir, 'optimized.pdf')
            
            with pikepdf.open(self.pdf_path) as pdf:
                # Remove images to reduce size
                for page in pdf.pages:
                    if '/Resources' in page and '/XObject' in page['/Resources']:
                        xobjects = page['/Resources']['/XObject']
                        # Remove image objects
                        to_remove = []
                        for name, obj in xobjects.items():
                            if obj['/Subtype'] == '/Image':
                                to_remove.append(name)
                        for name in to_remove:
                            del xobjects[name]
                
                pdf.save(optimized_path)
            
            return optimized_path
            
        except Exception as e:
            logger.error(f"Optimization failed: {e}")
            return self.pdf_path
    
    def get_page_preview(self, page_num: int = 1) -> Dict[str, Any]:
        """Get preview of specific page"""
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                if page_num <= len(pdf.pages):
                    page = pdf.pages[page_num - 1]
                    text = page.extract_text() or ""
                    
                    # Get tables on page
                    tables = page.extract_tables()
                    table_count = len([t for t in tables if t])
                    
                    return {
                        'page_number': page_num,
                        'text_preview': text[:500] + "..." if len(text) > 500 else text,
                        'table_count': table_count,
                        'has_content': bool(text.strip()) or table_count > 0
                    }
                return {'error': 'Page not found'}
        except Exception as e:
            return {'error': str(e)}
    
    def calculate_hash(self) -> str:
        """Calculate MD5 hash of PDF file"""
        hash_md5 = hashlib.md5()
        with open(self.pdf_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()