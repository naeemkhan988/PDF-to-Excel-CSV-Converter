import pandas as pd
import numpy as np
import re
from datetime import datetime
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

class DataCleaner:
    """Advanced data cleaning and transformation"""
    
    def __init__(self):
        self.patterns = {
            'date': [
                r'\d{1,2}/\d{1,2}/\d{2,4}',
                r'\d{4}-\d{1,2}-\d{1,2}',
                r'\d{1,2}-\d{1,2}-\d{2,4}',
                r'\d{1,2}\.\d{1,2}\.\d{2,4}',
                r'\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}'
            ],
            'currency': [
                r'^\$?\d{1,3}(?:,\d{3})*(?:\.\d{2})?$',
                r'^\£?\d{1,3}(?:,\d{3})*(?:\.\d{2})?$',
                r'^\€?\d{1,3}(?:,\d{3})*(?:\.\d{2})?$',
                r'^[A-Z]{3}\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})?$'  # Currency codes
            ],
            'percentage': r'^[-+]?\d*\.?\d+\s*%$',
            'email': r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
            'phone': [
                r'^(\+\d{1,2}\s?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}$',
                r'^\d{10}$',
                r'^\d{3}[-.\s]?\d{3}[-.\s]?\d{4}$'
            ],
            'url': r'^https?://(?:www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_\+.~#?&//=]*)$'
        }
    
    def clean_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Main cleaning pipeline"""
        if df.empty:
            return df
        
        df_clean = df.copy()
        
        # 1. Remove duplicate rows
        df_clean = self._remove_duplicates(df_clean)
        
        # 2. Clean column names
        df_clean.columns = self._clean_column_names(df_clean.columns)
        
        # 3. Handle missing values
        df_clean = self._handle_missing_values(df_clean)
        
        # 4. Clean text columns
        df_clean = self._clean_text_columns(df_clean)
        
        # 5. Detect and convert data types
        df_clean = self._detect_data_types(df_clean)
        
        # 6. Normalize data formats
        df_clean = self._normalize_formats(df_clean)
        
        # 7. Remove outliers (for numeric columns)
        df_clean = self._remove_outliers(df_clean)
        
        # 8. Validate and add metadata
        df_clean = self._add_metadata(df_clean)
        
        return df_clean
    
    def _remove_duplicates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate rows"""
        initial_rows = len(df)
        df_clean = df.drop_duplicates()
        removed = initial_rows - len(df_clean)
        if removed > 0:
            logger.info(f"Removed {removed} duplicate rows")
        return df_clean
    
    def _clean_column_names(self, columns: pd.Index) -> List[str]:
        """Clean and standardize column names"""
        cleaned = []
        seen = set()
        
        for col in columns:
            if not isinstance(col, str):
                col = str(col)
            
            # Clean the column name
            col_clean = col.strip()
            
            # Remove special characters except underscore
            col_clean = re.sub(r'[^\w\s]', '_', col_clean)
            
            # Replace multiple spaces with single underscore
            col_clean = re.sub(r'\s+', '_', col_clean)
            
            # Remove leading/trailing underscores
            col_clean = col_clean.strip('_')
            
            # Convert to Title Case
            col_clean = col_clean.title()
            
            # Ensure it's not empty
            if not col_clean:
                col_clean = 'Column'
            
            # Ensure uniqueness
            base_name = col_clean
            counter = 1
            while col_clean in seen:
                col_clean = f"{base_name}_{counter}"
                counter += 1
            
            cleaned.append(col_clean)
            seen.add(col_clean)
        
        return cleaned
    
    def _handle_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle missing values intelligently"""
        df_clean = df.copy()
        
        for col in df_clean.columns:
            # Skip if all values are missing
            if df_clean[col].isna().all():
                continue
            
            # Get column data type
            dtype = df_clean[col].dtype
            
            if pd.api.types.is_numeric_dtype(dtype):
                # For numeric columns, fill with median (robust to outliers)
                if df_clean[col].notna().sum() > 0:
                    fill_value = df_clean[col].median()
                    df_clean[col] = df_clean[col].fillna(fill_value)
                else:
                    df_clean[col] = df_clean[col].fillna(0)
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                # For datetime, fill with mode or forward fill
                mode_values = df_clean[col].mode()
                if not mode_values.empty:
                    df_clean[col] = df_clean[col].fillna(mode_values[0])
                else:
                    df_clean[col] = df_clean[col].ffill()
            else:
                # For text/object columns
                # Try to infer if it's categorical
                unique_count = df_clean[col].nunique()
                total_count = len(df_clean[col])
                
                if unique_count / total_count < 0.5:  # Likely categorical
                    mode_values = df_clean[col].mode()
                    if not mode_values.empty:
                        df_clean[col] = df_clean[col].fillna(mode_values[0])
                    else:
                        df_clean[col] = df_clean[col].fillna('Unknown')
                else:
                    df_clean[col] = df_clean[col].fillna('')
        
        return df_clean
    
    def _clean_text_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean text columns"""
        df_clean = df.copy()
        
        for col in df_clean.select_dtypes(include=['object']).columns:
            df_clean[col] = df_clean[col].apply(self._clean_text)
        
        return df_clean
    
    def _clean_text(self, value: Any) -> str:
        """Clean individual text value"""
        if pd.isna(value):
            return ''
        
        text = str(value)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Remove control characters
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
        
        # Remove non-printable characters
        text = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)
        
        # Standardize quotes
        text = text.replace('"', "'").replace('``', "'").replace("''", "'")
        
        # Remove leading/trailing quotes
        text = text.strip('"\'')
        
        return text.strip()
    
    def _detect_data_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect and convert data types"""
        df_clean = df.copy()
        
        for col in df_clean.columns:
            # Skip if column name indicates it's metadata
            if col.lower() in ['page', 'table_id', 'source', 'line']:
                continue
            
            # Try to convert to datetime
            date_converted = pd.to_datetime(df_clean[col], errors='coerce', infer_datetime_format=True)
            if not date_converted.isna().all() and date_converted.isna().mean() < 0.3:
                # Only convert if less than 30% are NaN
                df_clean[col] = date_converted
                continue
            
            # Try to convert to numeric
            # First, clean the string for numeric conversion
            def try_convert_numeric(x):
                try:
                    if pd.isna(x):
                        return np.nan
                    # Remove currency symbols, commas, etc.
                    x_str = str(x).replace('$', '').replace(',', '').replace(' ', '')
                    return float(x_str)
                except:
                    return np.nan
            
            numeric_converted = df_clean[col].apply(try_convert_numeric)
            if not numeric_converted.isna().all() and numeric_converted.isna().mean() < 0.5:
                df_clean[col] = numeric_converted
                continue
            
            # Check for boolean
            if df_clean[col].dtype == 'object':
                unique_vals = df_clean[col].unique()[:10]  # Check first 10 unique values
                if all(str(v).lower() in ['true', 'false', '1', '0', 'yes', 'no', 'y', 'n', 't', 'f'] 
                      for v in unique_vals if pd.notna(v)):
                    df_clean[col] = df_clean[col].map({
                        'true': True, 'True': True, '1': True, 'yes': True, 'y': True, 't': True,
                        'false': False, 'False': False, '0': False, 'no': False, 'n': False, 'f': False
                    })
        
        return df_clean
    
    def _normalize_formats(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize data formats"""
        df_clean = df.copy()
        
        for col in df_clean.columns:
            # Normalize dates
            if pd.api.types.is_datetime64_any_dtype(df_clean[col]):
                df_clean[col] = df_clean[col].dt.strftime('%Y-%m-%d %H:%M:%S')
            
            # Normalize numeric columns
            elif pd.api.types.is_numeric_dtype(df_clean[col]):
                # Round to appropriate decimal places based on value magnitude
                max_abs = df_clean[col].abs().max()
                if max_abs > 0:
                    if max_abs >= 1000:
                        decimals = 0
                    elif max_abs >= 100:
                        decimals = 1
                    elif max_abs >= 10:
                        decimals = 2
                    else:
                        decimals = 4
                    
                    df_clean[col] = df_clean[col].round(decimals)
        
        return df_clean
    
    def _remove_outliers(self, df: pd.DataFrame, threshold: float = 3.0) -> pd.DataFrame:
        """Remove extreme outliers using IQR method"""
        df_clean = df.copy()
        
        numeric_cols = df_clean.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            # Calculate IQR
            Q1 = df_clean[col].quantile(0.25)
            Q3 = df_clean[col].quantile(0.75)
            IQR = Q3 - Q1
            
            if IQR > 0:  # Only if there's variation
                lower_bound = Q1 - threshold * IQR
                upper_bound = Q3 + threshold * IQR
                
                # Clip values to bounds
                df_clean[col] = df_clean[col].clip(lower_bound, upper_bound)
        
        return df_clean
    
    def _add_metadata(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add cleaning metadata to DataFrame"""
        # Add cleaning timestamp
        df['_cleaned_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Add row number
        df.insert(0, '_row_number', range(1, len(df) + 1))
        
        return df
    
    def generate_report(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Generate comprehensive data quality report"""
        report = {
            'summary': {
                'total_rows': int(len(df)),
                'total_columns': int(len(df.columns)),
                'total_cells': int(len(df) * len(df.columns)),
                'memory_usage_mb': round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2)
            },
            'columns': {},
            'data_types': {},
            'quality_metrics': {}
        }
        
        # Column-level analysis
        for col in df.columns:
            col_data = df[col]
            
            report['columns'][col] = {
                'dtype': str(col_data.dtype),
                'unique_values': int(col_data.nunique()),
                'missing_values': int(col_data.isna().sum()),
                'missing_percentage': round(col_data.isna().mean() * 100, 2)
            }
            
            if pd.api.types.is_numeric_dtype(col_data):
                report['columns'][col].update({
                    'mean': float(col_data.mean()),
                    'median': float(col_data.median()),
                    'std': float(col_data.std()),
                    'min': float(col_data.min()),
                    'max': float(col_data.max()),
                    'skew': float(col_data.skew()) if len(col_data) > 1 else 0
                })
            
            elif pd.api.types.is_datetime64_any_dtype(col_data):
                report['columns'][col].update({
                    'min_date': str(col_data.min()),
                    'max_date': str(col_data.max()),
                    'date_range_days': (col_data.max() - col_data.min()).days if len(col_data) > 1 else 0
                })
            
            elif col_data.dtype == 'object':
                top_values = col_data.value_counts().head(5).to_dict()
                report['columns'][col]['top_values'] = {str(k): int(v) for k, v in top_values.items()}
        
        # Data type distribution
        dtypes = df.dtypes.value_counts().to_dict()
        report['data_types'] = {str(k): int(v) for k, v in dtypes.items()}
        
        # Quality metrics
        total_cells = len(df) * len(df.columns)
        missing_cells = df.isna().sum().sum()
        
        report['quality_metrics'] = {
            'completeness_score': round((total_cells - missing_cells) / total_cells * 100, 2),
            'missing_cells': int(missing_cells),
            'duplicate_rows': int(df.duplicated().sum()),
            'constant_columns': int((df.nunique() == 1).sum())
        }
        
        return report