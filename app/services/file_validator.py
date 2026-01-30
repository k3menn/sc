"""
File Validator - Validates MP3 files for upload

This module provides validation for MP3 files, checking both format and size
constraints before upload to SoundCloud.

Requirements: 2.1, 2.2
"""

from typing import Optional
from io import BytesIO
from mutagen.mp3 import MP3, HeaderNotFoundError
from mutagen import MutagenError
from dataclasses import dataclass

from app.exceptions import FileValidationError
from app.config import Config


@dataclass
class ValidationResult:
    """Result of file validation"""
    valid: bool
    error: Optional[str] = None


class FileValidator:
    """
    Validates MP3 files for format and size constraints.
    
    This validator ensures files meet SoundCloud's requirements:
    - Must be valid MP3 format
    - Must not exceed configured maximum size (default 500MB)
    """
    
    def __init__(self, max_file_size: Optional[int] = None):
        """
        Initialize the FileValidator.
        
        Args:
            max_file_size: Maximum file size in bytes (defaults to config)
        """
        self.max_file_size = max_file_size if max_file_size is not None else Config.MAX_FILE_SIZE_BYTES
    
    def validate_file(self, file_data: bytes) -> ValidationResult:
        """
        Validate MP3 file format and size.
        
        Args:
            file_data: Raw bytes of the file to validate
            
        Returns:
            ValidationResult indicating if file is valid and any error details
        """
        # Check file size first (faster than format validation)
        size_result = self._validate_size(file_data)
        if not size_result.valid:
            return size_result
        
        # Check MP3 format
        format_result = self._validate_mp3_format(file_data)
        if not format_result.valid:
            return format_result
        
        return ValidationResult(valid=True)
    
    def _validate_size(self, file_data: bytes) -> ValidationResult:
        """
        Validate file size against configured limit.
        
        Args:
            file_data: Raw bytes of the file
            
        Returns:
            ValidationResult indicating if size is valid
        """
        file_size = len(file_data)
        
        if file_size > self.max_file_size:
            size_mb = file_size / (1024 * 1024)
            max_size_mb = self.max_file_size / (1024 * 1024)
            return ValidationResult(
                valid=False,
                error=f"File size ({size_mb:.2f}MB) exceeds maximum allowed size ({max_size_mb:.0f}MB)"
            )
        
        return ValidationResult(valid=True)
    
    def _validate_mp3_format(self, file_data: bytes) -> ValidationResult:
        """
        Validate that file is a valid MP3 format.
        
        Uses mutagen library to parse MP3 headers and verify format.
        
        Args:
            file_data: Raw bytes of the file
            
        Returns:
            ValidationResult indicating if format is valid
        """
        try:
            # Create a file-like object from bytes
            file_obj = BytesIO(file_data)
            
            # Try to parse as MP3
            # This will raise an exception if the file is not a valid MP3
            audio = MP3(file_obj)
            
            # Additional validation: check that we got valid audio info
            if audio.info is None:
                return ValidationResult(
                    valid=False,
                    error="File does not contain valid MP3 audio information"
                )
            
            # Check that duration is reasonable (not zero or negative)
            if hasattr(audio.info, 'length') and audio.info.length <= 0:
                return ValidationResult(
                    valid=False,
                    error="File contains invalid MP3 audio duration"
                )
            
            return ValidationResult(valid=True)
            
        except HeaderNotFoundError:
            return ValidationResult(
                valid=False,
                error="File is not a valid MP3: MP3 header not found"
            )
        except MutagenError as e:
            return ValidationResult(
                valid=False,
                error=f"File is not a valid MP3: {str(e)}"
            )
        except Exception as e:
            return ValidationResult(
                valid=False,
                error=f"Error validating file format: {str(e)}"
            )
